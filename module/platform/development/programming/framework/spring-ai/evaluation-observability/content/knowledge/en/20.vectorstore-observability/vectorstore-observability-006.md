# Separating Retrieval Latency from Returned Document Quality

> **Chapter:** VectorStore Observability  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **retrieval performance** (latency, throughput, timeouts, availability) from **returned document quality** (relevance, recall, precision, ranking).
2. Read p50/p95/p99, throughput, and error rate by workload; understand why a fast query can still return unhelpful documents.
3. Evaluate documents against a labeled dataset using Precision@K, Recall@K, MRR, and nDCG@K; recognize each metric's limitations.
4. Analyze the effects of `topK`, similarity threshold, metadata filters, approximate nearest-neighbor search, hybrid retrieval, and reranking.
5. Use Spring AI VectorStore and Micrometer to record retrieval duration alongside actual result counts, then correlate with offline evaluators.
6. Design dashboards and A/B experiments to find the balance across speed, quality, cost, and security requirements.

## 1. Two Different Questions in a Single Retrieval

When a user asks "How long does the current refund policy allow for processing?", the RAG system must locate documents capable of answering the question. An operational measurement answers:

**"How long did the search call take, and did it complete?"**

A quality evaluation answers:

**"Are the returned documents relevant, sufficiently evidenced, and reasonably ranked?"**

These two questions can point in opposite directions:

- VectorStore returns 5 documents in 25 ms, yet all 5 discuss shipping policy. Good performance, poor retrieval quality.
- VectorStore takes 450 ms yet returns the exact refund policy and relevant FAQ. Good quality, performance may miss SLA.
- VectorStore takes 60 ms and returns the right source, yet the key document is dropped by reranking or truncated from the prompt. Good retrieval, insufficient final context.
- VectorStore times out after 2 seconds. There is no result set to grade relevance; this is a technical failure of the retrieval attempt, not a result set with 0 relevance.

### 1.1. Four Statuses to Report Separately

| Technical Result | Document Set Quality | Interpretation |
|---|---|---|
| SUCCESS | Good | Query completed and found useful sources |
| SUCCESS | Poor | Query completed yet documents are irrelevant or missing sources |
| SUCCESS | Unknown/N/A | No gold labels or criterion not applicable |
| ERROR/TIMEOUT | Not graded | No valid result set to evaluate retrieval quality |

Never convert a timeout into Precision@K = 0 or Recall@K = 0. Nor treat a query returning an empty list as a technical error when the API completed per contract: an empty result can be the right behavior for an undocumented question.

### 1.2. Pipeline Diagram and Evaluation Boundaries

```mermaid
flowchart TD
  A["Query + access context"] --> B["Build SearchRequest"]
  B --> C["Embedding / query vector"]
  C --> D["VectorStore search"]
  D --> E["Retrieved candidates"]
  E --> F["Rerank / deduplicate"]
  F --> G["Provided context"]
  G --> H["ChatModel generation"]
  H --> I["Answer evaluation"]
  D -.-> J["Latency, throughput, error"]
  E -.-> K["Precision@K, Recall@K, MRR, nDCG"]
  F -.-> L["Reranker quality"]
  G -.-> M["Context coverage / citation evidence"]
  I -.-> N["Relevance / groundedness"]
```

**Critical boundary:** Retriever Precision/Recall must use the document set returned immediately after VectorStore search. To evaluate a reranker, recompute on the post-rerank set. When grading answer groundedness/citations, use the documents actually placed into the prompt.

## 2. Measuring Retrieval Latency Properly

In Spring AI, search operations usually go through `VectorStore.similaritySearch(SearchRequest)`. Spring AI provides Micrometer Observation for VectorStore operations under `db.vector.client.operation`; `db.operation.name` is typically `query` for searches.

### 2.1. At Which Boundaries Should Latency Be Measured?

| Scope | Start to End | Meaning |
|---|---|---|
| Query embedding | Sending question to EmbeddingModel until vector returned | Query vector creation latency |
| VectorStore operation | Calling VectorStore method until results returned | Duration at the adapter boundary |
| Backend execution | Query execution inside the database/vector engine | Engine performance if exposed by backend |
| Retrieval workflow | Query rewrite/embedding/search/rerank until context selected | Time to finish retrieval stage |
| End-to-end request | Request received until answer returned | Actual user experience |

A VectorStore implementation may call `EmbeddingModel` internally inside `similaritySearch`. In that case, the timer at the VectorStore boundary may include embedding, network, and adapter processing; backend execution time may be only a fraction. Never assume the two numbers are equal.

Do not call `EmbeddingModel.embed(question)` a second time just to measure latency if the adapter already embeds queries internally. Doing so triggers extra requests, tokens, and cost without measuring the real pipeline.

### 2.2. p50, p95, and p99

Query latency varies with index size, filters, `topK`, caches, load, network, and question type. A single average can hide very slow queries.

| Metric | Interpretation | Use When |
|---|---|---|
| p50 | 50% of requests take at most this duration | Measuring typical experience |
| p95 | 95% of requests do not exceed this duration | Monitoring tail latency for most users |
| p99 | 99% of requests do not exceed this duration | Catching very slow outliers with enough samples |
| Mean | Total duration divided by measurement count | Watching general trends; sensitive to outliers |
| Max | Largest value in the window | Investigating spikes; never replaces p95/p99 |

Hypothetical example:

| Workload | p50 | p95 | p99 | Query Count |
|---|---:|---:|---:|---:|
| Simple filter, topK=3 | 28 ms | 65 ms | 110 ms | 20,000 |
| Multi-metadata filter, topK=5 | 55 ms | 240 ms | 510 ms | 8,000 |
| Large corpus, topK=20 | 90 ms | 430 ms | 900 ms | 4,000 |

Numbers illustrate how to read the table. Do not treat them as production SLAs. When comparing, hold backend, index, embedding model, filter profile, K, threshold, load, and measurement window constant—or explicitly document which variable changed.

### 2.3. Throughput, Concurrency, and Errors

Low latency under light load does not guarantee the system handles real traffic. Monitor together:

- **Throughput:** query operations per second.
- **Active operations:** observations currently executing.
- **Queue depth / connection pool wait:** time waiting for resources before the query actually runs, if exposed.
- **Error rate:** exception/timeout ratio over attempts.
- **Timeout rate:** count exceeding deadlines.
- **Returned count:** actual documents returned.
- **Resource saturation:** backend CPU, memory, I/O, network, and connection pools.

When throughput rises, p95 climbs, and active operations accumulate, the backend may be saturated. If the VectorStore span stays flat while the retrieval workflow slows down, look at query rewriting, embedding, or reranking.

### 2.4. Segment by Workload Properly

Avoid lumping all queries into one histogram when they differ sharply. Group using finite labels, such as:

- `store.role`: `policy-search` or `operations-search`.
- `db.system`: backend family.
- `db.operation.name`: `query`.
- `retrieval.profile`: `small-k`, `medium-k`, `large-k`.
- `filter.profile`: `public-policy`, `tenant-policy`.

Never put query text, document IDs, user IDs, arbitrary tenant IDs, or raw filters into metric labels. Those values can be sensitive and explode cardinality; for per-case investigation, use an access-controlled trace/evidence store.

## 3. Evaluating Returned Document Quality

Latency measures time; retrieval quality requires a labeled dataset specifying which documents are actually relevant to each question.

### 3.1. Building a Gold Set

Each case should contain:

- `caseId`: stable question identifier.
- `query`: reviewed question.
- `goldRelevantDocumentIds`: relevant document IDs labeled by domain experts.
- `relevanceGrades`: graded relevance scores if using multi-level relevance.
- `tenantScope`/`sourceScope`: permitted data scope in the test.
- `datasetVersion`: dataset version.
- `expectedNoEvidence`: whether it should return empty/abstain when no sources exist.

Example:

```yaml
datasetVersion: support-retrieval-v4
cases:
  - caseId: refund-001
    query: "How long does it take to process a refund?"
    goldRelevantDocumentIds:
      - refund-policy-v3
      - refund-faq-v2
    relevanceGrades:
      refund-policy-v3: 3
      refund-faq-v2: 2
      returns-policy-v2: 1
    expectedNoEvidence: false

  - caseId: no-source-002
    query: "A clause not present in the knowledge base"
    goldRelevantDocumentIds: []
    expectedNoEvidence: true
```

The schema above is an application-defined example, not a default Spring AI dataset format. Labels must be verified and versioned; with multiple annotators, maintain relevance guidelines and an adjudication process.

### 3.2. Label Quality Matters as Much as the Algorithm

A flawed gold set can cause teams to optimize a retriever toward the wrong target. For example:

- Two different chunks containing the same rule may both be valid.
- An outdated document shares keywords with the question yet is no longer active.
- A question requires two sources together, yet the gold set lists only one.
- A document has the right content yet belongs to another tenant or an unauthorized user.
- An overview document is partially relevant, whereas a specific policy provides sufficient proof.

Write labeling guidelines reflecting business rules: relevance, sufficiency, validity, access rights, and document role. Never treat lexical overlap or similarity scores as ground truth.

## 4. Common Retrieval Metrics

Let `G` be the set of document IDs labeled relevant for a case, `R_K` be the ranked set of K returned results, and `rel(d)` be the relevance grade of document d (e.g., 0–3).

### 4.1. Precision@K

Precision@K measures the fraction of top K results labeled relevant:

\[
\mathrm{Precision@K}=\frac{|G\cap R_K|}{K}.
\]

In this lesson, the denominator is fixed at K by evaluation convention. If the backend returns fewer than K items, missing positions count as non-relevant. Some libraries divide by the actual returned count instead; state your convention explicitly when using such libraries so comparisons are not skewed.

Example: gold set is `{refund-policy-v3, refund-faq-v2}`; top5 returns 1 relevant document. Precision@5 = 1/5 = 0.20.

Low precision usually indicates topK includes many irrelevant documents, though it does not show whether key sources were missed outside topK.

### 4.2. Recall@K

Recall@K measures the fraction of gold relevant documents found in top K:

\[
\mathrm{Recall@K}=\frac{|G\cap R_K|}{|G|},\qquad |G|>0.
\]

If the gold set has two needed documents and top5 finds one, Recall@5 = 1/2 = 0.50. Low recall means the retriever missed part of the labeled sources.

When `G=∅`, the formula is undefined. For no-source cases, evaluate abstention/no-unsupported-claim behavior separately rather than assigning Recall@K = 1 or 0.

### 4.3. Mean Reciprocal Rank (MRR)

MRR focuses on the position of the **first relevant result**:

\[
\mathrm{RR@K}=
\begin{cases}
1/r & \text{if the first relevant result is at rank }r\leq K\\
0 & \text{if no relevant result is in top K}
\end{cases}
\]

\[
\mathrm{MRR@K}=\frac{1}{N}\sum_{i=1}^{N}\mathrm{RR@K}_i.
\]

Example:

- Case A: first relevant result at rank 1 ⇒ RR = 1.
- Case B: at rank 2 ⇒ RR = 0.5.
- Case C: no relevant result in topK ⇒ RR = 0.

MRR is useful when users primarily need one good top source. It does not fully reflect the quality of multiple relevant documents appearing later.

### 4.4. nDCG@K

nDCG@K accounts for **graded relevance by rank**. It helps when documents have multiple relevance levels, such as:

- Grade 3: exact source, directly answers.
- Grade 2: strong supporting source.
- Grade 1: partially relevant.
- Grade 0: irrelevant.

Discounted Cumulative Gain:

\[
\mathrm{DCG@K}=\sum_{i=1}^{K}
\frac{2^{rel_i}-1}{\log_2(i+1)}.
\]

\[
\mathrm{nDCG@K}=\frac{\mathrm{DCG@K}}{\mathrm{IDCG@K}},
\]

where `IDCG@K` is the DCG of the ideal ordering sorted by descending grade. If `IDCG@K=0` (no labeled relevant documents), nDCG is undefined; handle that case per policy.

MRR and nDCG offer different views: MRR looks only at the first relevant result, whereas nDCG evaluates multiple results and graded relevance by rank.

### 4.5. Worked Calculation Example

Gold:

```text
refund-policy-v3   grade 3
refund-faq-v2      grade 2
returns-policy-v2 grade 1
```

Top5 results:

```text
1. shipping-guide-v1     grade 0
2. refund-policy-v3      grade 3
3. contact-page-v2       grade 0
4. refund-faq-v2         grade 2
5. returns-policy-v2     grade 1
```

We have:

- Precision@5 = 3/5 = 0.60.
- Recall@5 = 3/3 = 1.00.
- RR@5 = 1/2 = 0.50.
- nDCG@5 is less than 1 because the grade-3 document sits at rank 2 instead of rank 1, while the other relevant documents sit at ranks 4 and 5.

This example shows **perfect Recall@5 does not mean good ranking**. If context budget only permits taking the top two documents, the grade-3 source sits second behind an irrelevant document.

## 5. Combining Latency with Retrieval Quality

Never collapse both axes into an arbitrary single score that obscures their meaning. A useful approach is plotting or tabulating the **latency–quality frontier**:

| Config | Query p95 | Recall@5 | Precision@5 | Description |
|---|---:|---:|---:|---|
| A | 45 ms | 0.78 | 0.70 | Fast, misses many sources |
| B | 85 ms | 0.92 | 0.76 | Slower, strong coverage |
| C | 150 ms | 0.94 | 0.61 | Slightly higher recall, adds noise |
| D | 70 ms | 0.91 | 0.82 | Well balanced on this dataset |

Numbers are hypothetical. Config D looks balanced in the example, yet real decisions also depend on stability across question cohorts, cost, security, answer quality, and SLAs.

### 5.1. Pareto Frontier

A configuration is **dominated** if another configuration exists that is both at least as fast and at least as high-quality, and strictly better on at least one dimension. Non-dominated configurations form the Pareto frontier.

Example:

- If B has 85 ms latency and 0.92 Recall, while A has 45 ms and 0.78 Recall, neither wins on both axes.
- If D has 70 ms and 0.91 Recall, while E has 100 ms and 0.89 Recall, D beats E on both axes; E is dominated on these two metrics.

Never optimize one axis while ignoring constraints on the other. Set explicit release gates, such as p95 under SLA **and** Recall@5 above threshold, minimum Precision@5, and zero leakage.

### 5.2. Do Not Add Latency and Quality Into an Arbitrary Score

Latency measures time; Recall measures the fraction of found documents. The two quantities have different units and meanings. A formula like `score = 0.5 × Recall - 0.01 × latency` only makes sense if the organization has defined a utility function, normalized units, and weights backed by business requirements. Otherwise, report both axes separately and decide via gates/constraints.

## 6. Parameters Affecting Both Speed and Quality

### 6.1. topK

Raising `topK` usually increases the chance of catching more relevant documents and boosts Recall@K, yet it can:

- Increase candidates to read/rerank.
- Increase payload size from the backend.
- Increase prompt tokens if more documents enter context.
- Add noise if lower-ranked results are barely relevant.

Latency does not necessarily grow linearly; it depends on backend, ANN algorithm, caches, and adapter behavior. Measure returned count and context count separately.

### 6.2. Similarity Threshold

A higher threshold can trim weak results and raise Precision on some datasets, yet it can also drop needed sources and raise zero-results. Score semantics vary by distance/similarity metric and adapter. Never apply one default threshold across every embedding model/index.

### 6.3. Metadata Filters

Proper filters exclude out-of-scope data, support tenant isolation, and shrink candidate sets. Yet overly selective filters can reduce Recall; complex filters can slow queries if the backend lacks suitable indexes.

Distinguish:

- Was the filter requested in `SearchRequest`?
- Did the backend actually apply the filter per contract?
- Do returned documents satisfy the condition?
- Within the permitted set, did the retriever find enough relevant documents?

### 6.4. Approximate Nearest-Neighbor Search

ANN cuts search cost on large vector collections by avoiding exact scans across every vector. This trades recall relative to exact search against latency, memory, and index build cost.

When tuning ANN indexes/configs:

- Compare against an exact/brute-force baseline on a manageable subset.
- Measure ANN Recall@K against gold labels or exact reference results.
- Record index parameters, index version, corpus size, and filter strategy.
- Measure p95 across multiple load levels.
- Never confuse ANN Recall@K relative to exact neighbors with business-level relevance; those are two different ground truths.

### 6.5. Hybrid Search and Reranking

Hybrid retrieval can combine vector similarity with lexical/BM25 search to improve queries containing proper nouns, product codes, or exact keywords. A reranker uses another model/logic to reorder candidates.

Measure separately:

1. Vector candidate recall and latency.
2. Lexical candidate recall and latency.
3. Candidate fusion and overlap.
4. Reranker latency and post-rerank nDCG/MRR.
5. Prompt context after truncation and groundedness.

Measuring only VectorStore latency hides slowdowns in hybrid fusion or reranking. Grading only final outputs hides whether the retriever or reranker caused a regression.

## 7. Java: Recording Latency and Returned Counts with Spring AI

The example below uses `VectorStore`, `SearchRequest`, and Micrometer. Spring AI already provides VectorStore operation observations per configuration; custom metrics here record **returned count** and service-layer outcomes without creating a second timer named `db.vector.client.operation`.

### 7.1. Search Service

```java
import java.util.List;
import java.util.Objects;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public final class RetrievalTelemetryService {
    private final VectorStore vectorStore;
    private final MeterRegistry registry;
    private final Timer retrievalTimer;
    private final DistributionSummary returnedCount;
    private final Counter querySuccess;
    private final Counter queryError;
    private final Counter queryEmpty;

    public RetrievalTelemetryService(
            VectorStore vectorStore,
            MeterRegistry registry) {
        this.vectorStore = Objects.requireNonNull(vectorStore);
        this.registry = Objects.requireNonNull(registry);

        this.retrievalTimer = Timer.builder("app.rag.retrieval.duration")
                .description("Duration of VectorStore call from the service layer")
                .tag("store.role", "policy-search")
                .register(registry);

        this.returnedCount = DistributionSummary
                .builder("app.rag.retrieval.returned.documents")
                .description("Actual number of documents returned")
                .tag("store.role", "policy-search")
                .register(registry);

        this.querySuccess = Counter.builder("app.rag.retrieval.outcomes")
                .tag("store.role", "policy-search")
                .tag("outcome", "success")
                .register(registry);
        this.queryError = Counter.builder("app.rag.retrieval.outcomes")
                .tag("store.role", "policy-search")
                .tag("outcome", "error")
                .register(registry);
        this.queryEmpty = Counter.builder("app.rag.retrieval.empty")
                .tag("store.role", "policy-search")
                .register(registry);
    }

    public List<Document> search(
            String query,
            int topK,
            double similarityThreshold,
            String trustedFilterExpression) {

        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }
        if (topK < 1 || topK > 50) {
            throw new IllegalArgumentException("topK outside application limits");
        }
        if (!Double.isFinite(similarityThreshold)
                || similarityThreshold < 0
                || similarityThreshold > 1) {
            throw new IllegalArgumentException("Invalid threshold");
        }

        SearchRequest.Builder builder = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .similarityThreshold(similarityThreshold);
        if (trustedFilterExpression != null
                && !trustedFilterExpression.isBlank()) {
            builder.filterExpression(trustedFilterExpression);
        }

        Timer.Sample sample = Timer.start(registry);
        try {
            List<Document> results = Objects.requireNonNull(
                    vectorStore.similaritySearch(builder.build()),
                    "VectorStore returned null");

            sample.stop(retrievalTimer);
            querySuccess.increment();
            returnedCount.record(results.size());
            if (results.isEmpty()) {
                queryEmpty.increment();
            }
            return results;
        }
        catch (RuntimeException error) {
            sample.stop(retrievalTimer);
            queryError.increment();
            throw error;
        }
    }
}
```

**Timer scope:** `app.rag.retrieval.duration` measures the service-layer call in the example. It may encompass internal embedding, network, and adapter processing depending on the implementation. Spring AI's `db.vector.client.operation` observation may measure the same span at the framework layer; the two timers overlap, so never sum them.

**Filters:** `trustedFilterExpression` must only be passed from an authorization-verified service. This example is insufficient for multi-tenancy if callers can pass arbitrary raw strings. Production requires building filters from the security context and a structured builder API appropriate for the adapter version.

**Thresholds:** checking `[0,1]` is an illustrative guardrail for an assumed contract. Verify the actual score/threshold domain of your backend and adapter; do not assume all similarity scores share the same convention.

### 7.2. Why Record Returned Count?

`topK=5` does not guarantee the backend returns five documents. `returnedCount` reveals the actual result count for comparison against zero-results and gold sets. However, this number alone cannot tell whether results are relevant; pair it with offline evaluators.

### 7.3. Evaluating Quality Off the Serving Path

Do not load entire gold label sets into production services to compute Recall@K on every request. An evaluation runner can take:

- Query fixtures.
- Gold document IDs/grades.
- Retrieved candidate IDs from captured evidence.
- Dataset/index/embedding versions.

Then compute retrieval metrics on test/canary pipelines. This avoids exposing gold labels at runtime and prevents turning user data into uncontrolled benchmarks.

## 8. Prometheus/Micrometer: Tracking Latency Separately from Quality

### 8.1. Spring AI Duration Metrics

The VectorStore observation `db.vector.client.operation` can be exported through a Micrometer registry. Following Prometheus naming conventions, the timer may expose series:

```text
db_vector_client_operation_seconds_count
db_vector_client_operation_seconds_sum
db_vector_client_operation_seconds_max
```

Verify exact names at your exporter endpoint. To compute query throughput:

```promql
sum by (db_system) (
  rate(db_vector_client_operation_seconds_count{
    db_operation_name="query"
  }[5m])
)
```

Average latency by backend:

```promql
sum by (db_system) (
  rate(db_vector_client_operation_seconds_sum{
    db_operation_name="query"
  }[5m])
)
/
sum by (db_system) (
  rate(db_vector_client_operation_seconds_count{
    db_operation_name="query"
  }[5m])
)
```

This is average latency, not p95. When no samples exist, do not interpret a 0 denominator as 0 latency.

### 8.2. p95 When Histograms Are Enabled

If the registry/exporter emits `_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le, db_system) (
    rate(db_vector_client_operation_seconds_bucket{
      db_operation_name="query"
    }[5m])
  )
)
```

Without buckets, the formula yields no data. Configure appropriate histograms and check sample counts and bucket boundaries; `_max` is not a substitute for p95.

### 8.3. Retrieval Quality Metrics Are Separate Metrics

Precision@K/Recall@K are usually computed from labeled evaluation datasets rather than emitted automatically by VectorStore timers. An evaluation runner can export aggregate metrics such as:

```text
app_rag_retrieval_recall_at_k
app_rag_retrieval_precision_at_k
app_rag_retrieval_mrr
app_rag_retrieval_ndcg_at_k
```

These are **suggested application-defined metric names**, not default Spring AI meters. Attach finite labels such as governed dataset version, store role, config cohort, and K. Never put `caseId`, document IDs, or query text into metric labels.

### 8.4. Two-Axis Dashboard

| Dashboard Panel | Metrics | Question |
|---|---|---|
| Retrieval performance | p50/p95/p99, throughput, timeouts/errors, active operations | Is search fast and stable? |
| Retrieval output | returned count, zero-result rate, duplicate/stale rate | Are result sets anomalous? |
| Retrieval relevance | Precision@K, Recall@K, MRR, nDCG@K | Are documents relevant and well ranked? |
| RAG context | selected count, provided count, context tokens | Do key sources reach the model? |
| Answer quality | Relevance, groundedness, citation pass | Are answers grounded in sources? |
| Cost | Embedding/query, rerank, prompt/completion tokens | Did config changes raise cost? |
| Lineage | Index, embedding, prompt, model, pipeline, dataset versions | Which version caused the shift? |

Never mix operation ERRORs into quality FAILs; report evaluation coverage separately to avoid artificially inflated pass rates when many cases failed to grade.

## 9. Designing A/B Experiments and Finding the Balance

To learn why a new configuration is faster or higher quality, hold non-target factors constant.

### 9.1. Experiment Matrix

For example, testing `topK` and `threshold`:

```text
                     threshold
                  0.60   0.75   0.90
topK = 3            A1     A2     A3
topK = 5            B1     B2     B3
topK = 10           C1     C2     C3
```

Each configuration runs on identical:

- Dataset and gold labels.
- Corpus snapshot/index version.
- Embedding model and query rewrite.
- Filter/tenant policy.
- Backend version and test load.
- Reranker, context budget, and generation model if measuring end-to-end.

If embedding model or index also changes, document it explicitly as a multi-variable experiment; never attribute all gains solely to `topK`.

### 9.2. Hypothetical Results Example

| Config | Query p95 | Recall@5 | Precision@5 | nDCG@5 | Avg Context Tokens |
|---|---:|---:|---:|---:|---:|
| A1 | 42 ms | 0.76 | 0.82 | 0.79 | 1,050 |
| B2 | 68 ms | 0.91 | 0.84 | 0.90 | 1,520 |
| C3 | 125 ms | 0.96 | 0.61 | 0.78 | 2,900 |

Observations:

- A1 is fast with decent precision, yet misses some sources.
- B2 is slower yet improves recall/ranking with moderate context size.
- C3 finds nearly all sources yet pulls in noisy documents, inflating context tokens.

No single configuration fits every workload. Product-code lookups require high precision; broad policy synthesis may require higher recall. You can segment by query profile while bounding cardinality and never letting models choose access scopes.

### 9.3. Pareto Frontier and Release Gates

A configuration is dominated if another configuration is both faster-or-equal and higher-or-equal quality, and strictly better on at least one dimension. Remaining configurations form the Pareto frontier.

Illustrative release gate:

```yaml
retrievalReleasePolicy: retrieval-v3
gates:
  queryP95MsAtMost: 250
  minimumRecallAt5: 0.90
  minimumPrecisionAt5: 0.70
  minimumNdcgAt5: 0.85
  crossTenantLeakageAllowed: 0
  mandatoryEvaluationCoverage: 1.0
```

These are hypothetical product thresholds, not Spring AI defaults. Data leakage risks can never be traded off for great latency or recall. Mandatory ERROR cases must be re-evaluated before claiming coverage passes.

## 10. Causes Behind Shifts on Both Axes

### 10.1. Latency Rises While Quality Stays Flat

Possible causes:

- Overloaded backend or long connection pool waits.
- New filter lacks a proper index.
- Larger index or changed query plan.
- `topK` increased while result relevance stayed similar.
- Slower embedding provider without ranking changes.
- Retries/backoff increasing attempt counts.

Check query spans, DB metrics, active operations, connection pools, provider spans, and attempt counts.

### 10.2. Quality Drops While Latency Stays Flat

Possible causes:

- Query embedding model differs from document embedding model.
- Corpus or index alias switched to stale/incomplete data.
- Overly narrow filter or bad metadata.
- Similarity threshold set too high.
- Tuned ANN parameters degraded ranking.
- Query rewrite distorted intent.
- Gold labels or business sources changed while the dataset stayed stale.

Check index manifest, embedding version, filter evidence, `topK`/threshold, result IDs/ranks, and gold labels.

### 10.3. Both Latency and Quality Drop

Often a sign the system is skipping work:

- `topK` slashed aggressively.
- Threshold raised, returning fewer candidates.
- Filter accidentally excludes valid documents.
- ANN search traded accuracy for speed.
- Reranking disabled or candidate pool shrunk.
- Query rewrite/embedding bypassed by a fallback.

A faster pipeline is not automatically a better pipeline. Check quality gates before shipping.

### 10.4. Both Latency and Quality Rise

Possible causes:

- Raised `topK` to boost recall.
- Added hybrid retrieval.
- Added reranker reordering step.
- Query expansion or multi-query retrieval.
- Increased ANN search depth/candidate pool.

Assess whether the quality gain justifies added latency/cost, and whether caching, index/filter tuning, or a lighter reranker can optimize it.

## 11. Implementation Errors vs. Evaluation Statuses

| Situation | Technical Status | Quality Status |
|---|---|---|
| Backend query times out | ERROR/TIMEOUT | No result set to grade |
| Backend returns 0 docs validly | SUCCESS | PASS/FAIL/N/A per gold set and policy |
| Backend returns wrong docs without exception | SUCCESS | Retrieval FAIL if gold labels prove it |
| Retrieval evidence lost | May be SUCCESS | Evaluation ERROR if mandatory data missing |
| Query succeeds yet reranker drops gold doc | SUCCESS | Reranker quality FAIL |
| Query and context right, ChatModel hallucinates | SUCCESS | Groundedness FAIL |
| Judge times out | Retrieval may SUCCESS | Evaluation ERROR |

For each run, store `technicalOutcome`, `retrievalQualityStatus`, and `evaluationStatus` separately. Avoid one `success=false` field representing all error types.

### 11.1. Evaluation Coverage

Suppose 100 applicable cases:

| Retrieval Evaluation Status | Case Count |
|---|---:|
| PASS | 72 |
| FAIL | 18 |
| ERROR | 7 |
| NOT_RUN | 3 |

Quality pass rate over graded cases:

\[
\mathrm{QualityPassRate}=\frac{72}{72+18}=80\%.
\]

Coverage over graded vs. attempted cases:

\[
\mathrm{Coverage}=\frac{72+18}{72+18+7}=92.78\%.
\]

The three NOT_RUN cases remain unfinished work; report them separately rather than silently dropping them. Use N/A only when a criterion truly does not apply per policy—never as a substitute for ERROR.

## 12. Investigation Runbook When Retrieval Latency or Quality Shifts

1. **Pick the exact cohort:** backend, store role, operation, environment, and time window.
2. **Verify traffic/samples:** throughput, sample count, concurrency, retries, and timeouts.
3. **Break down latency:** query embedding, VectorStore operation, retrieval workflow, rerank, and end-to-end.
4. **Check technical errors:** network, 429/503, timeouts, connection pools, and backend resources.
5. **Check query configuration:** `topK`, threshold, filter profile, query rewrite, ANN/index parameters.
6. **Reconcile versions:** corpus snapshot, index, embedding model, adapter/backend, reranker, and pipeline.
7. **Recompute retrieval quality:** Precision@K, Recall@K, MRR, nDCG on the same gold dataset.
8. **Inspect context:** retrieved candidates, selected results, and provided context.
9. **Evaluate end-to-end:** relevance, groundedness, citations, tokens, cost, and application latency.
10. **Verify after fix:** rerun the same dataset under identical conditions; document root cause and outcome.

### 12.1. Quick Diagnostic Table

| Symptom | Check First | Do Not Jump to Conclusions |
|---|---|---|
| Query p95 rises | Timers, DB load, filters/indexes, connection pool | Do not blame embedding without a dedicated span |
| Recall@K drops | Gold IDs, embedding/index/filter/`topK` | Do not blame ChatModel |
| Precision@K drops | Ranks, candidate pool, threshold, hybrid fusion | Do not assume latency is the cause |
| MRR drops | Position of the first relevant document | Do not look only at result counts |
| nDCG drops | Relevance grades by rank | Do not ignore graded quality levels |
| Zero-results spike | Threshold/filter/index/corpus | Do not call every zero-result a backend error |
| Latency drops, recall drops | `topK`/ANN/filter/fallback | Do not declare optimization a success |
| Good query, poor answer | Rerank, provided context, prompt/model | Do not immediately blame VectorStore |
| Judge ERRORs rise | Judge provider and evidence capture | Do not turn into retrieval FAIL |

## 13. Self-Guided Practice Lab

**Scenario:** A Spring AI application answers refund policies via RAG. The team wants to compare the current config (`topK=5, threshold=0.70`) against a new config (`topK=10, threshold=0.75`). Meanwhile, query p95 is rising and users report answers rely on poorly relevant sources.

Requirements:

1. Create a dataset of at least 30 queries with gold document IDs and relevance grades 0–3, including no-source cases.
2. Call `VectorStore.similaritySearch(SearchRequest)` and record latency, errors, returned counts, and result IDs/ranks.
3. Compute Precision@5, Recall@5, MRR@5, and nDCG@5 under a stated convention.
4. Run baseline/candidate on identical corpus, index, embedding model, filter policy, and backend version.
5. Enable histograms to track p50/p95/p99; record sample counts, throughput, and active operations.
6. Compare the query embedding span against the VectorStore span to check whether embedding duration is included inside it.
7. Try increasing `topK` alone, then changing threshold alone; never change both when isolating individual causes.
8. Verify tenant filters using cross-tenant fixtures and confirm zero leakage.
9. Persist retrieved candidates, reranked results, and provided context to cross-check citations/groundedness.
10. Build a latency–quality dashboard, identify Pareto-optimal configs, and enforce release gates.
11. Classify one timeout case, one valid zero-result case, and one query-success-yet-retrieval-FAIL case.
12. Write a runbook detailing which evidence to inspect when p95 increases while Recall stays constant.

**Self-check questions:**

- Why can a 20 ms query still have poor retrieval quality?
- What two distinct questions do Precision@K and Recall@K answer?
- When the gold set is empty, why can Recall@K not be automatically set to 1?
- How does MRR differ from nDCG?
- Why cannot p95 be replaced by max?
- How can raising `topK` boost Recall while making the prompt less focused?
- How does ANN recall against exact nearest neighbors differ from business-level relevance?
- When a query times out, why should Recall@K not be set to 0?
- Why must `retrievedCandidates` and `providedContext` be evaluated separately?
- When two configs cannot win simultaneously on latency and quality, how do you apply the Pareto frontier?

## 14. Implementation Checklist

- [ ] Measure VectorStore operation latency, retrieval workflow latency, and end-to-end latency separately.
- [ ] Record p50/p95/p99, throughput, active operations, errors/timeouts, and sample counts.
- [ ] Verify whether query embedding sits inside or outside the VectorStore timer for your implementation.
- [ ] Never call embedding a second time just to measure latency.
- [ ] Maintain gold-labeled datasets with clear versioning for retrieval evaluation.
- [ ] Compute Precision@K, Recall@K, MRR, and nDCG@K under consistent conventions.
- [ ] Handle cases without gold documents separately; never divide by 0 or auto-assign scores.
- [ ] Record `topK`, threshold, filter profile, backend/index, and embedding versions.
- [ ] Separate operation SUCCESS/ERROR from retrieval quality PASS/FAIL/N/A.
- [ ] Measure `returnedCount`; never equate it with relevance or `topK`.
- [ ] Evaluate the impact of ANN, hybrid retrieval, and reranking at each stage.
- [ ] Capture retrieved candidates, reranked results, and provided context separately.
- [ ] Restrict metric labels to finite values; keep queries, document IDs, and tenant IDs out of tags.
- [ ] Compare A/B runs on the same dataset/corpus and explicitly record changed variables.
- [ ] Use latency–quality Pareto frontiers or release gates instead of arbitrary composite scores.
- [ ] Report evaluation ERROR/coverage and NOT_RUN separately without inflating quality pass rates.
- [ ] Combine relevance, groundedness, citations, tokens, cost, and SLAs before release.

## Summary

Retrieval latency and returned document quality are two distinct axes. Micrometer/Spring AI lets you observe VectorStore duration, throughput, and errors; only labeled datasets let you evaluate whether retrieved documents are relevant, sufficiently comprehensive, and well ranked via Precision@K, Recall@K, MRR, and nDCG@K. A fast query can return wrong sources; a slow query can return good documents; a timed-out query has no result set to score.

To evaluate a RAG pipeline reliably, keep technical outcomes and quality verdicts separate, record `topK`/threshold/filter/index/embedding versions, inspect each stage across ANN/hybrid/reranking/context assembly, and compare latency against retrieval quality on the same dataset. Linking traces with provided context, answer evaluation, tokens, and costs lets teams choose configurations balancing speed, accuracy, and budget instead of optimizing a single isolated metric.

## References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations and metrics for VectorStore, ChatModel, and EmbeddingModel.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `SearchRequest`, `similaritySearch`, `topK`, and metadata filtering.
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): relevance/fact-checking evaluation in AI applications.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): count, total time, max, and histograms.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate` and `histogram_quantile`.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, trace context, and duration breakdown.
- [Stanford IR Book — Evaluation in Information Retrieval](https://nlp.stanford.edu/IR-book/): precision, recall, ranking, and evaluating IR systems.
