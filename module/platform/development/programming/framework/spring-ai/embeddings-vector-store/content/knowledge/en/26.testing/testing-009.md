# Running Retrieval Regression Evaluation with a Frozen Dataset and Configuration

After changing an embedding model, chunking strategy, metadata filter, search parameters, or vector database, the system may still execute without errors while the quality of retrieved documents drops. A small change can push critical documents out of `topK`, increase noisy results, or slow down queries. Retrieval regression evaluation catches these shifts before release.

A comparable benchmark must keep **corpus, query set, relevance judgments, and run configuration** frozen. When only one factor changes—such as `topK` or an index algorithm—metric differences can be attributed to that change. When changing the embedding model, you must regenerate vectors for the entire corpus using the new model and record the model version; never mix vectors from two embedding spaces in the same comparison.

With Spring AI, `VectorStore` and `SearchRequest` provide the boundary for executing retrieval. An external evaluator runs the same queries, collects the ranked list of `Document` results, cross-references qrels, and computes metrics such as Precision@K, Recall@K, MRR, and nDCG. Results are compared against a stored baseline to decide whether the change passes quality, latency, and stability thresholds.

## 1. What Is Retrieval Regression?

Retrieval regression occurs when a system change degrades the retrieval quality or operational characteristics compared to a reference version. Changes may come from:

- Embedding provider, model, or model version.
- Parser, content normalization, chunk size, overlap, or chunker version.
- Metadata schema, filter expressions, or tenant policies.
- `VectorStore` backend, index schema, or distance metric.
- ANN algorithm, HNSW/IVF parameters, or search configuration.
- `topK`, threshold, query preprocessing, or reranking.
- Spring AI library, driver, or backend versions.

Not every shift is a regression. A release might slightly reduce Recall@K while cutting latency or cost substantially. Acceptance decisions should rest on product goals and agreed guardrails rather than a single isolated metric.

Regression evaluation differs from simple functional testing. A functional test can prove `VectorStore` returns `Document` records without throwing exceptions, yet it cannot prove the returned list remains as good as the baseline.

## 2. Four Components to Freeze

A benchmark run must explicitly identify four components:

| Component | What to Freeze | Why It Matters |
|---|---|---|
| Corpus | Sources, snapshot, parser, chunker, chunk IDs, and content | Defines the searchable dataset |
| Query set | Query text, query ID, filters, and query groups | Ensures the exact same questions are evaluated |
| Qrels | Relevant documents/passages and relevance grades | Provides the ground-truth reference |
| Run configuration | Embedding, `VectorStore`, index, `SearchRequest`, and evaluator | Defines how vectors are generated and ranked |

If any of the four components changes, record a new version. For example, keeping the query set while updating qrels is an evaluation standard recalibration; new results must not be compared as though only the retrieval algorithm changed.

Alongside these four components, record the execution environment: JDK, Spring Boot, Spring AI, and driver versions, backend image, hardware or resource limits, and run date. These factors can affect latency, ANN rankings, and reproducibility.

## 3. Freezing the Corpus and Chunking Pipeline

The benchmark corpus must have a deterministic snapshot. Never pull documents directly from live mutable sources during a benchmark run, because the same commit could receive different content across two runs.

A corpus manifest should record:

- `corpusVersion` or snapshot ID.
- List of `sourceId` and `sourceRevision`.
- Source content hashes.
- Parser name/version and normalization rules.
- Chunker name/version, size, and overlap.
- List of `chunkId`, `sourceId`, and `chunkHash`.
- Metadata affecting filters.
- Snapshot timestamp and source/chunk counts.

Abbreviated manifest example:

~~~yaml
corpusVersion: knowledge-2026-11-01
parser:
  name: markdown-parser
  version: 2.3.0
chunker:
  name: token-window
  version: 1.4.0
  chunkSize: 500
  overlap: 80
documents:
  - sourceId: refund-policy
    revision: rev-18
    contentHash: sha256:8f3a...
    chunkCount: 6
  - sourceId: payment-guide
    revision: rev-07
    contentHash: sha256:29bc...
    chunkCount: 4
~~~

Do not record only the chunk count. Two corpora with identical chunk counts can still hold different content. Source hashes and chunk hashes catch content changes when counts stay the same.

When evaluating retrieval parameters alone, keep generated chunk texts and vectors fixed. When evaluating a new parser or chunker, that constitutes a corpus representation change; regenerate chunks, embeddings, and indexes using the new pipeline, then compare the two generations with distinct manifests.

## 4. Freezing the Query Set

The query set should represent real-world needs while remaining stable across runs. Each query should include:

| Field | Meaning |
|---|---|
| `queryId` | Stable identifier |
| `queryText` | Original query text |
| `queryGroup` | Business group or question category |
| `expectedTenant` | Tenant in the test context if applicable |
| `filterExpression` | Applied metadata predicates |
| `language` | Query language |
| `expectedBehavior` | Answerable, unanswerable, or requires multiple sources |

Example:

~~~yaml
querySetVersion: retrieval-queries-3
queries:
  - queryId: q-refund-window
    queryText: How long do I have to request a refund?
    queryGroup: policy-time-limit
    language: vi
    filterExpression: tenantId == 'tenant-a' && status == 'active'
    expectedBehavior: answerable
  - queryId: q-payment-method
    queryText: Which payment methods are supported?
    queryGroup: product-capability
    language: vi
    filterExpression: tenantId == 'tenant-a' && status == 'active'
    expectedBehavior: answerable
~~~

Preserve diacritics, casing, and whitespace in `queryText` if that reflects the real input received by the system. If the application runs a query-normalization step, store both the raw query and normalized query or record the preprocessing version. Never normalize benchmark inputs differently from the production flow.

Never alter the query set to boost metrics after a change. When new questions must be added, publish a new `querySetVersion` and rerun the baseline on the new set for a valid full comparison.

## 5. Freezing Qrels and the Relevance Rubric

Qrels are relevance judgments for each query. A qrel record typically contains `queryId`, `documentId`, and `relevance grade`:

~~~text
queryId             documentId                  grade
q-refund-window     refund-policy-eligibility    3
q-refund-window     refund-process               2
q-refund-window     refund-faq                   2
q-refund-window     payment-overview             1
q-payment-method    payment-guide                3
q-payment-method    supported-cards              2
~~~

You can use a rubric such as:

| Grade | Interpretation |
|---:|---|
| 3 | Directly answers the question and contains complete key information |
| 2 | Clearly supports answering but lacks some details |
| 1 | Related or provides supporting context |
| 0 | Does not help answer |

Qrels must be judged by domain experts. If the candidate pool contains only documents from the legacy system, qrels can be biased toward legacy rankings. Pool candidates from multiple methods, judge newly surfaced documents, and record the rubric version.

Unjudged documents are not automatically irrelevant. Define an explicit policy for unjudged documents; record the count of unjudged results and expand the candidate pool when needed. If a query has no relevant documents, evaluate it separately in a no-answer category instead of dividing Recall by zero.

## 6. Freezing Granularity and Deduplication Rules

Spring AI's `VectorStore` typically returns `Document` records at chunk granularity, whereas qrels may label relevance at the source-document level. Choose a consistent granularity before comparing:

- **Chunk-level:** each chunk is one result; fits cases where the LLM consumes chunks directly.
- **Document-level:** group chunks by `sourceId`/`documentId`; fits products displaying source citations.
- **Passage-level:** evaluate specific evidence spans that need not align with chunk boundaries.

If qrels are at the document level, group results by `documentId` before computing metrics. Otherwise, five chunks from the same document could count as five hits even though the user receives only one source.

Deduplication rules must match between baseline and candidate. For example, retain the highest-scoring chunk per document and continue down the list until reaching K documents. Document the rule clearly because it changes Precision@K, Recall@K, MRR, and nDCG.

## 7. Freezing EmbeddingModel Configuration

The embedding model defines the vector space. Record:

- Provider and logical endpoint.
- Model name and version/deployment.
- Vector dimensionality.
- Options affecting output such as input type or dimensions.
- Adapter/Spring AI version.
- Batching, retry, and normalization handling if any.

Example:

~~~yaml
embedding:
  provider: provider-a
  model: embedding-model-v3
  modelVersion: 2026-10
  dimensions: 1536
  normalization: provider-default
~~~

When comparing only `topK`, filters, or ANN parameters, reuse the same generated vector artifacts to isolate the retrieval change. When changing the model or model version, re-embed the entire corpus and query set with the new model. Never compare query vectors from model B against document vectors from model A in the same index.

Some providers do not guarantee byte-for-byte pinned model implementations. In such cases, record timestamps, deployments, model aliases, and vector artifact hashes; use metric thresholds or confidence intervals rather than demanding bitwise-identical scores.

## 8. Freezing VectorStore and Index Configuration

Record the following details:

| Component | Example |
|---|---|
| Backend | PostgreSQL/PGvector or Redis Search |
| Backend version | PostgreSQL 16 + specific `pgvector` version |
| Index name | `knowledge-index` |
| Dimensions | `1536` |
| Distance metric | `COSINE` |
| Index algorithm | `HNSW` or `FLAT` |
| Algorithm parameters | `m`, `efConstruction`, `efSearch` if supported by backend |
| Metadata schema | Field names, types, and filter semantics |
| Data generation | ID of the loaded corpus generation |

ANN indexes are approximate. Identical data and queries can fluctuate due to algorithm randomness, concurrency, build order, or backend settings. For benchmarks measuring algorithm quality, record index parameters and run multiple trials when variance is significant.

If the backend supports exact search or `FLAT`, use it as a reference to separate data/embedding issues from ANN recall loss. Exact search is more resource-intensive but valuable on small corpora or verification samples.

## 9. Freezing SearchRequest and the Reranking Pipeline

`SearchRequest` settings must be recorded alongside the benchmark:

- Query text and query preprocessing version.
- `topK`.
- Similarity threshold if used.
- Filter expression and metadata context.
- Backend-specific parameters if any.
- Reranker model/version and candidate input count.
- Final result count passed into context.

Configuration example:

~~~yaml
retrieval:
  topK: 20
  similarityThreshold: null
  filterPolicyVersion: tenant-filter-2
  reranker:
    enabled: true
    model: reranker-v2
    modelVersion: 2026-09
    candidateK: 20
    outputK: 5
~~~

When comparing candidate retrieval, measure metrics before reranking. When comparing rerankers, hold the input candidate list fixed whenever possible. This isolates whether improvements stem from candidate fetching or from re-ordering.

If `filterExpression` changes, that changes the permitted search scope. Verify both quality and access-scope correctness; never treat returning more results by dropping a tenant filter as a retrieval improvement.

## 10. Creating a Reusable Baseline

A baseline is the reference outcome of an approved configuration. A baseline record should store:

- Run ID and timestamp.
- Git commit or release version.
- Corpus, query set, and qrels versions.
- Embedding model and vector artifact versions.
- Backend/index/`SearchRequest` configuration.
- Evaluator version and metric definitions.
- Aggregate results and breakdowns per query group.
- Latency, throughput, error rate, and resource observations.

Example:

~~~yaml
baselineId: retrieval-baseline-2026-11
corpusVersion: knowledge-2026-11-01
querySetVersion: retrieval-queries-3
qrelsVersion: qrels-5
embeddingVersion: embedding-model-v3-2026-10
indexVersion: pgvector-hnsw-4
evaluatorVersion: retrieval-evaluator-2
metrics:
  precisionAt5: 0.82
  recallAt10: 0.91
  mrrAt10: 0.88
  ndcgAt10: 0.86
latencyMs:
  p50: 42
  p95: 115
~~~

The metric values above merely illustrate baseline structure, not universal target thresholds for every product. An official baseline must be generated from a verified run on the project's actual data and configuration.

Never overwrite an approved baseline. When a candidate is approved, create a new baseline version and retain history to compare across releases.

## 11. Running the Exact Same Query Set on Baseline and Candidate

A regression pass should:

1. Restore or materialize the exact corpus snapshot.
2. Load vector artifacts matching the model version.
3. Build the index using the candidate configuration.
4. Execute the same query set, filters, and `topK`.
5. Save ranked IDs, scores, required metadata, and per-query latency.
6. Compute metrics using the same evaluator version.
7. Compare against the baseline per query and per query group.

If baseline and candidate use separate indexes, ensure both are populated with the exact same corpus generation. If sharing a backend, isolate indexes/namespaces so they never overwrite each other's data.

Store raw per-query results, not just averages. Raw rankings help investigate which queries lost documents, which documents dropped in rank, and which filters altered the result set.

## 12. Measuring Precision@K, Recall@K, MRR, and nDCG

Compute metrics using consistent definitions across every run:

\[
P@K = \frac{\text{relevant results in top K}}{K}
\]

\[
R@K = \frac{\text{relevant results in top K}}{\text{all judged relevant documents}}
\]

\[
RR(q) = \frac{1}{rank_{\text{first relevant}}}
\]

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q} RR(q)
\]

For multi-grade relevance:

\[
DCG@K = \sum_{i=1}^{K}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@K = \frac{DCG@K}{IDCG@K}
\]

Precision measures top-K cleanliness; Recall measures coverage; MRR emphasizes the first relevant hit; nDCG evaluates ranking quality with graded relevance. Pick a primary metric aligned with retrieval goals and use the others as guardrails.

When reporting, state the cutoff, relevance threshold, granularity, deduplication rules, unjudged-document policy, and how unanswerable queries are handled. If any of these conventions change, numbers are no longer directly comparable to older baselines.

## 13. Comparing Per Query Instead of Only Averages

An average score can mask severe regressions on a subset of queries. For each `queryId`, store:

- Baseline ranking and candidate ranking.
- Baseline metric and candidate metric.
- Metric delta.
- Relevant documents lost or demoted.
- Newly surfaced noisy documents.
- Latency and error status.

Comparison table example:

| Query | Baseline nDCG@10 | Candidate nDCG@10 | Delta | Notes |
|---|---:|---:|---:|---|
| q-refund-window | 0.92 | 0.90 | -0.02 | Roughly stable |
| q-payment-method | 0.88 | 0.61 | -0.27 | Lost primary guide document |
| q-account-access | 0.79 | 0.83 | +0.04 | Improved |

These values are illustrative only. When a large negative delta appears, inspect the query, filter, corpus, vectors, and rank changes before concluding the root cause. A query failing due to timeout must be reported as an execution failure, never counted as a successful query returning zero results.

## 14. Setting Regression Detection Thresholds

Thresholds should reflect drops that are meaningful to the product. You can use:

- **Absolute threshold:** metric must not fall below a minimum floor.
- **Relative threshold:** metric must not drop more than a set percentage/margin versus baseline.
- **Per-query guardrail:** critical query groups must not degrade beyond a tight bound.
- **Operational threshold:** p95 latency, timeout rate, or error rate must not exceed limits.

Illustrative policy example:

~~~yaml
regressionPolicy:
  primaryMetric: ndcgAt10
  minimumPrimaryMetric: 0.82
  maxRelativeDrop:
    recallAt10: 0.03
    precisionAt5: 0.05
  latency:
    maxP95IncreasePercent: 15
  criticalQueryGroups:
    policy-and-compliance:
      maxNdcgDrop: 0.02
~~~

Do not copy example thresholds into production without measuring your baseline and aligning with product owners. On small query sets, metrics can fluctuate sharply; pair thresholds with sample sizes and uncertainty estimates.

You can bootstrap over queries to estimate confidence intervals for the candidate-vs-baseline delta. Use paired comparisons: run every query on both configurations, then compute differences per query. This eliminates variance caused by comparing different sets of questions.

Do not look solely at whether the overall average passes. A critical query group can drop steeply even when the macro-average stays within bounds.

## 15. Distinguishing Quality Regressions from Infrastructure Variance

Benchmark outcomes can degrade due to data or algorithms, or due to an overloaded backend, unready containers, or slow networks.

Distinguish these states:

| State | Symptom | Action |
|---|---|---|
| Quality regression | Queries succeed yet ranking/metrics drop | Inspect corpus, embeddings, index, filters, and reranker |
| Infrastructure regression | Latency, timeouts, or error rate spike | Inspect resources, network, pools, and backend |
| Data mismatch | Corpus, qrels, or vector artifacts differ from baseline | Invalidate comparison and rebuild exact snapshot |
| Evaluator mismatch | Metric definitions or deduplication changed | Rerun with a fixed evaluator version |
| Incomplete run | Failed queries or missing results | Mark run invalid; never record errors as zero-result queries |

Compare quality metrics only across queries that succeeded under identical conditions. Also report the query success rate; if the candidate suffers more timeouts, never drop failed queries and claim quality improved while ignoring the failure rate.

## 16. Storing Raw Results and Ensuring Reproducibility

A per-query raw result can contain:

~~~json
{
  "runId": "candidate-2026-11-29-01",
  "queryId": "q-refund-window",
  "corpusVersion": "knowledge-2026-11-01",
  "querySetVersion": "retrieval-queries-3",
  "configVersion": "pgvector-hnsw-candidate-5",
  "status": "SUCCESS",
  "latencyMs": 48,
  "rankedResults": [
    {
      "documentId": "refund-policy-eligibility",
      "rank": 1,
      "score": 0.91
    },
    {
      "documentId": "refund-process",
      "rank": 2,
      "score": 0.86
    }
  ]
}
~~~

You do not need to store full sensitive text in reports. Store IDs, scores, hashes, and approved metadata; full text stays inside the controlled test corpus.

To reproduce a run, retain:

- Corpus and query set manifests.
- Qrels version.
- Vector artifacts or the ability to regenerate them.
- Index configuration and backend version.
- `SearchRequest` configuration.
- Evaluator version.
- Per-query raw results.
- Logs/traces for failed queries.

If a provider does not guarantee identical embeddings over time, store generated vector artifacts for retrieval-only benchmarks. When re-evaluating the provider itself, run a dedicated benchmark carrying model/timestamp metadata and compare quality on a synchronously re-embedded corpus.

## 17. Integrating with Spring AI VectorStore

Spring AI provides `VectorStore` and `SearchRequest` to execute the same query against the chosen configuration:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class BenchmarkRetriever {

    private final VectorStore vectorStore;

    public BenchmarkRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(
            String query,
            int topK,
            String filterExpression) {

        SearchRequest.Builder builder = SearchRequest.builder()
            .query(query)
            .topK(topK);

        if (filterExpression != null && !filterExpression.isBlank()) {
            builder.filterExpression(filterExpression);
        }

        return vectorStore.similaritySearch(builder.build());
    }
}
~~~

The evaluator receives the `Document` list in the exact order returned by the backend, converts it into ranked IDs at the chosen granularity, and computes metrics. Log the actual `SearchRequest` executed so the benchmark does not report one configuration while the service applies a different filter or `topK`.

If the application defines multiple `VectorStore` beans, inject the intended bean via a qualifier or dedicated benchmark adapter. Never let the benchmark accidentally run against an auto-configured local backend instead of the candidate backend under evaluation.

## 18. Structuring the Benchmark Runner

You can decompose the benchmark runner into components:

| Component | Responsibility |
|---|---|
| Dataset loader | Reads corpus manifest, query set, and qrels |
| Environment verifier | Verifies backend, index, and versions |
| Retrieval runner | Executes queries through `VectorStore` |
| Result normalizer | Normalizes rankings and deduplicates |
| Metric evaluator | Computes Precision, Recall, MRR, and nDCG |
| Regression comparator | Compares candidate against baseline |
| Report writer | Saves summary, raw results, and failure details |

Pseudo flow:

~~~text
load baseline manifest
load candidate manifest
assert same corpus/query/qrels/evaluator versions
verify candidate backend and index

for each query in fixed query set:
    execute candidate SearchRequest
    record status, ranked IDs, scores and latency
    if execution succeeded:
        normalize ranking
        calculate query metrics
    else:
        record execution failure

aggregate metrics by query and query group
compare candidate metrics with baseline
apply quality and operational guardrails
write immutable benchmark report
return PASS, REGRESSION or INVALID_RUN
~~~

When comparing a new embedding model, the manifest may differ in `embeddingVersion`, yet corpus source snapshot, query set, and qrels must remain equivalent. Vector artifacts and indexes must be rebuilt synchronously with the candidate model. The comparator must recognize this as a model comparison so it does not require identical vector artifacts to the baseline.

## 19. Running Regression Evaluation in CI/CD

A CI pipeline can organize steps as:

1. **Validate manifests:** verify corpus, query, qrels, and evaluator versions.
2. **Prepare backend:** launch Testcontainers or an isolated vector test environment.
3. **Load snapshot:** ingest corpus/vector artifacts per manifest.
4. **Verify index:** check dimensions, metadata schema, index type, and backend version.
5. **Run benchmark:** execute the full query set with candidate configuration.
6. **Evaluate:** compute metrics and latency.
7. **Compare:** compare against baseline and enforce regression policy.
8. **Publish report:** archive report, raw rankings, and configuration details.
9. **Gate release:** block or require review if thresholds are violated.

You can split into two tiers:

- **Pull request smoke benchmark:** small, fast query set focused on critical cases and obvious breaks.
- **Scheduled/full benchmark:** full query set, per-group breakdown, repeated runs when ANN exhibits variance, and deeper latency profiling.

Never update the baseline automatically as soon as a candidate finishes. Create a new baseline only after results are reviewed and approved. Otherwise, a regression can quietly become the new standard unnoticed.

## 20. Handling ANN and Non-Determinism

Approximate nearest neighbor search may not return identical absolute rankings on every run, especially if indexes are built in different orders or backend resources change. To control this:

- Pin backend versions and index parameters.
- Use the exact same corpus and vector artifacts.
- Avoid running benchmarks while indexes are rebuilding or backends are overloaded.
- Use exact search as a reference whenever possible.
- Run multiple trials for ANN when variance is significant.
- Report mean and variance/spread of metrics and latency.
- Set thresholds based on measured baseline variance rather than guessing.

If a change improves a single run while other runs fluctuate widely, evidence is insufficient to claim a sustained improvement. Record trial count and environment conditions in the report.

## 21. Root-Cause Analysis When a Regression Is Detected

When metrics drop, analyze in order:

1. **Verify run validity:** do corpus, query set, qrels, filters, and evaluator match expected versions?
2. **Verify data:** do source/chunk counts, hashes, and generations match?
3. **Verify embeddings:** are model, dimensions, and vector artifacts compatible?
4. **Verify index:** check schema, distance metric, ANN parameters, and index status.
5. **Verify query:** check preprocessing, `topK`, threshold, and filters.
6. **Verify reranker:** check candidate inputs, model version, and `outputK`.
7. **Verify infrastructure:** check latency, timeouts, pools, CPU, RAM, and backend logs.
8. **Query-level analysis:** which relevant documents disappeared or dropped in rank?

Vary one factor at a time in controlled experiments to isolate root causes. If you simultaneously change chunker, embedding model, index, and threshold, you cannot tell which factor moved the metrics.

## 22. Deciding PASS, REGRESSION, or INVALID_RUN

Avoid a generic binary pass/fail status alone. Three outcomes clarify the diagnosis:

| Status | Condition | Action |
|---|---|---|
| `PASS` | Valid run and all guardrails satisfied | Allow next review/release step |
| `REGRESSION` | Valid run yet metrics or operational thresholds violated | Investigate, tune, or roll back |
| `INVALID_RUN` | Dataset/config mismatch, backend failure, or missing query results | Fix environment and rerun; never use as quality evidence |

If a query times out, never assign a metric of 0 and call it a quality regression without distinguishing execution failure. Report both the failure rate and quality over succeeded queries; a release gate may still block on reliability even if ranking quality on succeeded queries stayed flat.

A report should include a summary:

~~~yaml
runId: candidate-2026-11-29-01
status: REGRESSION
baselineId: retrieval-baseline-2026-11
candidateConfig: pgvector-hnsw-candidate-5
validQueries: 198
failedQueries: 2
metrics:
  ndcgAt10:
    baseline: 0.86
    candidate: 0.81
    delta: -0.05
  recallAt10:
    baseline: 0.91
    candidate: 0.88
    delta: -0.03
latency:
  p95BaselineMs: 115
  p95CandidateMs: 128
violations:
  - ndcgAt10 below minimum threshold
~~~

This is an illustrative report structure. Actual conclusions must be drawn from metrics computed by your project's benchmark.

## 23. Protecting Data and Benchmark Integrity

Queries and corpora may contain internal information or user data. When storing benchmark artifacts:

- Use only snapshots approved for test environments.
- Mask or anonymize personal data if unnecessary for evaluation.
- Never store API keys, tokens, or credentials in manifests.
- Restrict read access to corpora and raw results.
- Never send sensitive content to external providers without authorization.
- Store hashes or IDs instead of full content where possible.
- Maintain change history and reviewers for qrels updates.

Qrels are a critical evaluation asset. Changing labels can shift metrics without any software changes; therefore, version and review them like production reference data.

## 24. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Corpus changes between two runs | Deltas do not isolate retrieval config | Pin snapshots and hashes |
| Query set changes silently | Metrics become incomparable | Version the query set |
| Qrels reflect only baseline outputs | Evaluation bias | Build diverse candidate pools and audit labels |
| Comparing vectors from two models together | Vectors live in incompatible spaces | Re-embed full corpus/queries synchronously |
| Storing only average metrics | Cannot pinpoint regressing queries | Store per-query ranked IDs and metrics |
| Omitting filter expressions | May compare different data scopes | Version `SearchRequest` and filters |
| Counting chunks instead of documents | Multiple chunks from one source inflate hits | Pick granularity and deduplicate |
| Treating timeouts as zero-results | Masks infrastructure failures | Separate `SUCCESS_NO_RESULTS` and `SEARCH_FAILURE` |
| Auto-promoting baselines | Regressions become the new standard | Require review before promoting baselines |
| Running ANN while index is rebuilding | Unstable metrics and latency | Wait for readiness and log index state |
| Measuring quality while ignoring latency | Ranking improves while system stalls | Enforce both quality and operational guardrails |

## 25. Retrieval Regression Evaluation Workflow

~~~mermaid
flowchart TD
    A["Select approved baseline"] --> B["Load versioned corpus, query set, and qrels"]
    B --> C["Verify embedding and index configuration"]
    C --> D["Run the same SearchRequest on candidate"]
    D --> E["Save ranked IDs, scores, latency, and errors"]
    E --> F["Compute Precision@K, Recall@K, MRR, and nDCG"]
    F --> G["Compare per query and query group"]
    G --> H["Apply quality and latency guardrails"]
    H --> I{"Valid run meeting thresholds?"}
    I -->|Yes| J["PASS and send for review"]
    I -->|No, valid run| K["REGRESSION: investigate or roll back"]
    I -->|Missing data/bad config| L["INVALID_RUN: fix environment and rerun"]
    J --> M["Approve and create new baseline version"]
~~~

Execution sequence:

1. Select an approved baseline.
2. Restore exact versions of the corpus, query set, and qrels.
3. Verify embedding artifacts, backend, and index.
4. Run the candidate with the same queries, filters, and cutoffs.
5. Save raw rankings, scores, latency, and errors.
6. Compute metrics and compare per query.
7. Check critical query groups and operational guardrails.
8. Conclude `PASS`, `REGRESSION`, or `INVALID_RUN`.
9. Promote the candidate to a new baseline only after review.

## 26. Checklist Before Approving a Retrieval Change

- Corpus snapshot and content hashes are frozen.
- Parser/chunker versions and chunk IDs are recorded.
- Query set and qrels are separately versioned.
- Relevance rubric and unjudged policy are documented.
- Chunk/document/passage granularity and deduplication are consistent.
- Embedding provider, model, version, and dimensions are recorded.
- `VectorStore` backend, index, metric, and ANN parameters are recorded.
- `SearchRequest`, `topK`, threshold, and filter expressions are frozen.
- Evaluator version and metric formulas are unchanged between runs.
- An immutable baseline and per-query raw rankings exist.
- Precision@K, Recall@K, MRR, nDCG, and latency are captured.
- Per-query-group and critical-query breakdowns exist.
- Failed queries are separated from zero-result queries.
- Regression thresholds and operational guardrails are agreed upon.
- New baselines are created only after review.

## 27. Principles to Apply

When running retrieval regression evaluation with a frozen dataset and configuration:

1. Freeze corpus, query set, qrels, and evaluator versions.
2. Record manifests for the parser, chunker, embedding model, and vector index.
3. Keep vector artifacts fixed when comparing retrieval parameters alone.
4. Re-embed the entire corpus and queries when comparing a new embedding model.
5. Execute identical queries, filters, cutoffs, and deduplication rules.
6. Save raw rankings and per-query metrics, not just averages.
7. Track Precision@K, Recall@K, MRR, nDCG alongside latency and error rate.
8. Use paired comparisons and confidence intervals when the query set is large enough.
9. Distinguish quality regressions, infrastructure regressions, and invalid runs.
10. Promote baselines only after results have been reviewed.

Regression evaluation turns retrieval changes into reproducible comparisons. When corpora, queries, relevance labels, and configurations are versioned, teams know whether a change made results better or worse, which queries were affected, and whether the cause lies in embeddings, chunking, indexing, filtering, or reranking. This lets teams release Spring AI systems with clear evidence of retrieval quality across every version.
