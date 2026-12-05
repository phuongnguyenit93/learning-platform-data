# Measuring the Impact of Rewrite, Multi-Query, Hybrid Search, and Rerankers

## Why Evaluate Each Retrieval Technique Separately?

A Retrieval-Augmented Generation (RAG) pipeline can combine multiple techniques to improve evidence discovery: query rewriting, generating multiple queries (multi-query), combining semantic and keyword search (hybrid search), and reranking results. Each technique addresses a different weakness, yet each can also increase latency, cost, or inject noisy results into the context.

You cannot conclude a pipeline is better merely because it returns more `Document` objects or produces answers that look convincing on a few examples. You must measure the impact of each technique independently on the same question set, corpus, access permissions, and baseline configuration. Only afterward should you evaluate combined effects and operational costs.

For example, a follow-up question like “What about the case where an old key was leaked?” can benefit from rewriting using conversation history. Multi-query can retrieve additional documents via different phrasings. Hybrid search helps locate exact API names or error codes that embeddings may miss. A reranker can push the passage that truly answers the question to the top. However, if rewriting drops critical conditions, multi-query generates duplicate queries, hybrid fusion is imbalanced, or the reranker misjudges relevance, quality can degrade.

In the **SPRING_AI_RAG** module, retrieval evaluation must answer four questions: was the evidence found, are results ranked in the right order, which technique produced the change, and is the improvement worth the cost?

## Distinguishing Pipeline Stages and Their Roles

The four techniques operate at different points in the pipeline:

- **Query rewriting:** transforms a question into a clearer or standalone form before searching, often using conversation history to supply missing subjects and terminology.
- **Multi-query:** generates multiple queries representing different perspectives or phrasings, then merges the resulting document sets.
- **Hybrid search:** combines semantic search signals (vector) with keyword search signals (lexical/BM25) to leverage the strengths of both.
- **Reranking:** takes the retrieved candidate set and reorders it by relevance to the specific question.

~~~mermaid
flowchart TD
    Q[Original question] --> R[Query rewriting]
    R --> M[Multi-query generation]
    M --> V[Vector search]
    M --> L[Keyword search]
    V --> F[Candidate fusion]
    L --> F
    F --> D[Deduplicate]
    D --> RR[Reranker]
    RR --> K[Final Top K]
    K --> C[Context and citations]
    C --> A[ChatModel]
~~~

Not every application needs all four techniques. You might use only hybrid search, or rewrite only history-dependent questions. Each technique should be enabled conditionally and evaluated on the query groups it is designed to improve.

Distinguish retrieval quality from generation quality. If the right evidence never enters the candidate set, `ChatModel` cannot ground its answer in it. If the evidence is present yet the answer is wrong, the root cause may lie in the prompt, generative model, context formatting, or multi-source synthesis.

## Building a Labeled Evaluation Dataset

Meaningful evaluation requires a representative question set and ground-truth evidence labels (qrels). Each sample should record the question, conversation context if any, user scope, relevant `Document` objects or chunks, and the relevance level of each result.

An evaluation record can include:

| Field | Content |
|---|---|
| `query_id` | Stable identifier of the question |
| `question` | Original question |
| `conversation_history` | Required history turns, if testing rewrite |
| `tenant_scope` | Data scope permitted in the test |
| `relevant_document_ids` | IDs of `Document` items capable of supporting the answer |
| `relevance_grade` | Relevance level, e.g., 0–3 |
| `expected_facts` | Facts required to answer accurately |
| `query_category` | Question group such as conversational, identifier, multi-intent, or multilingual |

Example:

~~~json
{
  "query_id": "q-014",
  "question": "What should be done if an old key is leaked?",
  "conversation_history": [
    "I am learning about the API key rotation process for the payment service."
  ],
  "relevant_document_ids": [
    "api-key-policy-v3-chunk-12",
    "incident-runbook-v2-chunk-08"
  ],
  "relevance_grade": {
    "api-key-policy-v3-chunk-12": 3,
    "incident-runbook-v2-chunk-08": 2
  },
  "query_category": "contextual_follow_up"
}
~~~

Grades 0–3 are an illustrative convention: 0 irrelevant, 1 weakly related, 2 useful, 3 directly supports the answer. The evaluation team must agree on labeling guidelines and may use two independent annotators for critical questions. Disagreements should be reviewed rather than treating one person's labels as absolute truth.

The evaluation set should cover both easy and hard queries:

- Standalone questions, follow-up questions, and questions with ambiguous pronouns.
- Class names, method names, endpoints, error codes, and configuration strings requiring exact matching.
- Questions requiring synthesis across multiple documents or evidence passages.
- Vietnamese queries searching English documents and vice versa if the system supports it.
- Out-of-corpus questions, under-specified questions, and questions with false premises.
- New/old documents, different versions, and metadata filtering cases.

Do not create questions solely by copying document headings. The test suite must reflect how users actually ask questions, including paraphrases, abbreviations, typos, and queries with no answer in the repository.

## Establishing a Baseline and Holding Conditions Constant

Before testing new techniques, establish a simple, reproducible baseline. For example: original query, vector search, a fixed `topN` configuration, no rewrite, no multi-query, no hybrid, and no reranker.

Then create variants that change only one factor at a time:

| Variant | Rewrite | Multi-query | Retrieval | Reranker |
|---|---|---|---|---|
| B0 – Baseline | Off | Off | Vector | Off |
| B1 – Rewrite | On | Off | Vector | Off |
| B2 – Multi-query | Off | On | Vector | Off |
| B3 – Hybrid | Off | Off | Vector + keyword | Off |
| B4 – Rerank | Off | Off | Vector | On |
| B5 – Combined | Policy-based | On | Hybrid | On |

This table is an illustrative experiment matrix. Define clearly which components B5 enables and do not use it in place of single-variable experiments. If B5 beats the baseline, you cannot yet tell which technique drove the improvement or whether interactions occurred among them.

Hold the following conditions constant across each comparison:

- Same corpus snapshot, `Document` IDs, metadata, and document versions.
- Same embedding model and chunking configuration, unless that is the variable under test.
- Same tenant/filters and access-control policies.
- Same candidate count or resource budget when the goal is a fair comparison.
- Same question set, relevance labels, and data exclusion rules.
- Same generation model, prompt, and context budget when measuring end-to-end.
- Record model IDs, parameters, adapter versions, and index configurations.

If you change `topK`, chunk size, embedding model, and reranker simultaneously, results cannot be attributed to any single technique. Each run must save its configuration for reproducibility and comparison.

## Retrieval Evaluation Metrics

### Hit Rate and Recall@K

**Hit Rate@K** measures the proportion of queries where at least one relevant document appears in the top K results. This metric answers “was at least one piece of evidence found?”.

**Recall@K** measures the proportion of relevant evidence found in the top K results relative to all labeled relevant evidence:

`Recall@K = relevant documents in top K / total relevant documents`

If a question has four relevant `Document` items and the top 10 contains three of them, Recall@10 is 0.75. Recall matters when the answer requires multiple sources or multiple pieces of evidence.

### Precision@K

Precision@K measures the proportion of top K results that are genuinely relevant:

`Precision@K = relevant documents in top K / K`

If the system returns fewer than K results, standardize the calculation: you can use the actual returned count as the denominator and report result count alongside. Never mix conventions across runs.

High Precision means the result set has less noise; high Recall means more relevant evidence was found. The two goals can trade off against each other. Rerankers are usually expected to improve Precision at small top-k; candidate retrieval needs to preserve Recall across a broader pool.

### MRR

Mean Reciprocal Rank (MRR) measures the position of the first relevant result:

`RR(q) = 1 / rank of first relevant result`

`MRR = mean of RR(q) across all questions`

If the first piece of evidence appears at rank 1, reciprocal rank is 1; at rank 4, it is 0.25. MRR is useful when the user or pipeline needs at least one solid piece of evidence near the top.

### nDCG@K

Normalized Discounted Cumulative Gain (nDCG@K) evaluates ranking when documents have varying degrees of relevance. A highly relevant result at the top of the list is worth more than the same result at the bottom.

DCG can be computed with gains based on relevance grades, typically using a position-discounted formula normalized against the ideal ranking (IDCG). By common convention, nDCG falls in the range 0–1; the closer to 1, the closer the order is to ideal.

### Additional metrics

| Metric | Answers What Question |
|---|---|
| MAP@K | How well are all relevant results ranked across queries? |
| Candidate coverage | How many queries have at least one piece of evidence in the candidate set before reranking? |
| Unique document ratio | How many unique results do multi-query/hybrid produce after deduplication? |
| Duplicate rate | How many duplicate results repeat across queries or sources? |
| No-result rate | How many queries finish with zero results found? |
| Citation support rate | Do citations point to documents that truly support the statements? |

Never report just one metric. For instance, Recall@20 rising while Precision@5 drops may indicate a broader candidate set with noisier top ranks. Inspect multiple values of K alongside cost.

## Measuring the Impact of Query Rewriting

Rewriting aims to clarify a question before retrieval. Evaluation should focus on context-dependent queries while still checking already standalone queries to detect side effects.

Experiment design:

1. Run the baseline with original questions.
2. Run the same questions with rewrites based on verified history.
3. Use the same retriever, filters, `topK`, and corpus.
4. Save both the original question and the rewritten query in protected traces.
5. Measure Recall@K, MRR, nDCG, and the rate of mis-rewritten queries.
6. Also measure latency and tokens of the rewrite model.

Beyond retrieval metrics, evaluate **rewrite preservation**: does the new query retain the exact subject, intent, version, timeframe, and conditions of the original question? A longer query does not automatically mean a better one. You can score attributes such as:

- Does the added subject actually appear in the history?
- Are the latest conditions preserved intact?
- Were exact identifiers like method names or error codes altered?
- Did the rewrite introduce ungrounded assumptions or facts?
- Were already standalone questions altered unnecessarily?

Report results separately for contextual follow-up queries and standalone queries. If rewriting improves conversational queries while hurting identifier queries, enable rewriting only when context dependency is detected. When output is invalid or the rewrite model times out, fall back to the original question per a defined policy.

## Measuring the Impact of Multi-Query

Multi-query generates multiple queries from one question, typically to cover different phrasings or aspects. Result sets are merged and deduplicated before reranking or context selection.

For example, the question “How do I handle a leaked API key?” might generate sub-queries:

- Procedure for revoking a leaked API key.
- How to issue and distribute replacement credentials.
- How to update services still using the old key.
- How to verify and monitor after key rotation.

Evaluate:

- **Union recall:** does the union of results uncover additional relevant evidence?
- **Marginal recall gain:** how much new evidence does each added query uncover?
- **Duplicate rate:** do the queries return the exact same chunks too often?
- **Query diversity:** do the queries genuinely cover distinct aspects?
- **Question drift:** do sub-queries drift away from the original intent?
- **Cost per query:** how much do search calls and query-generation tokens increase?

You can measure recall after merging lists prior to reranking. If multi-query only increases `Document` counts without increasing unique relevant evidence, the benefit may be small. If sub-queries locate distinct documents that are all useful for a multi-part question, recall and coverage can rise noticeably.

When generating multiple queries, cap their count, remove duplicate or near-duplicate queries, and preserve critical identifiers intact. Never let the model invent tenant conditions or permission filters. Every sub-query must use the exact same authenticated retrieval scope.

## Measuring the Impact of Hybrid Search

Hybrid search combines vector retrieval and lexical retrieval. Vector search suits semantically equivalent phrasings; keyword search excels at API names, error codes, abbreviations, and exact phrases.

You can compare three branches:

1. Vector-only.
2. Keyword-only.
3. Hybrid vector + keyword.

Do not simply add raw vector and BM25 scores if they sit on different scales. A common method is Reciprocal Rank Fusion (RRF), combining ranks from each list:

`RRF(d) = Σ 1 / (k + rank_i(d))`

Where `rank_i(d)` is the rank of `Document d` in source `i`'s list; `k` is a constant dampening the influence of top positions. RRF uses ranks rather than assuming scores across sources share the same scale.

Hybrid evaluation should measure:

- Recall@N for vector-only, keyword-only, and hybrid.
- Precision@K and nDCG@K after fusion.
- Improvement rate on identifier queries.
- Unique `Document` count after deduplication.
- Sensitivity to weights or fusion parameters, if applicable.
- Per-branch latency and total latency.

Query slicing is crucial. Hybrid can strongly improve queries containing error codes, method names, or configuration keys while barely changing general conceptual queries. Dataset-wide averages can obscure this distinction.

## Measuring the Impact of Rerankers

A reranker takes a topN candidate set and reorders it by relevance to the query. Evaluate both the pre-rerank candidate set and the post-rerank ordering.

Basic experiment:

1. Run the retriever to produce the exact same candidate set for both branches.
2. Branch A keeps the original retrieval ordering.
3. Branch B runs the reranker on that exact candidate set.
4. Compare MRR, nDCG@K, Precision@K, and answer evidence rate at final K.
5. Measure rerank latency, call count, tokens, or model cost.

Holding the candidate set constant is critical. If the rerank branch also uses a different retriever or different `topN`, you cannot tell whether improvements came from the candidate set or the ranking algorithm.

A reranker cannot recover documents absent from `topN`. Therefore, always measure Recall@N before reranking. If Recall@N is low, improve queries, filters, chunking, embeddings, hybrid search, or increase N in a controlled way before concluding the reranker is poor.

Also measure cases where the reranker degrades quality: true evidence pushed below topK, authoritative documents down-ranked, or passages with exact identifiers rated low due to brief wording. Analyze errors by query type and source.

## Measuring Interactions Between Techniques

Techniques can complement or cancel each other out. Rewriting can help vector search yet strip identifiers needed by keyword search. Multi-query can boost hybrid recall yet multiply duplicate results. A reranker can order a fused pool better, yet its cost scales with candidate count.

Do not test each technique solely in isolation; once single-factor results are in, test justified combinations:

| Combination | Hypothesis to Verify |
|---|---|
| Rewrite + vector | Clarified follow-up questions help embeddings retrieve better |
| Multi-query + vector | Multiple phrasings increase candidate recall |
| Vector + keyword | Offsets semantic and exact-match weaknesses |
| Hybrid + reranker | Diverse candidate pool gets reordered for the query |
| Rewrite + hybrid | Clearer query improves both semantic and lexical retrieval |
| Multi-query + hybrid + reranker | Broad coverage followed by selecting the best evidence, though cost may spike |

If resources permit, use a factorial design to measure main effects and interactions. For example, toggling four components creates multiple configurations. You do not have to run every combination if cost is high; choose hypothesis-driven ablations and critical query groups. Clearly document which combinations were tested to avoid extrapolating from one setup to another.

## Example Evaluation Harness in Java

You can build an evaluation harness independent of production services. The harness runs the same query set across multiple strategies, logs retrieval results, and computes metrics offline. The interfaces below are defined by the application to decouple specific Spring AI and provider implementations.

~~~java
import java.util.List;
import java.util.Map;

public record EvaluationQuery(
        String id,
        String question,
        List<String> history,
        Map<String, Integer> relevanceGrades) {
}

public record RetrievedItem(
        String documentId,
        double score,
        int rank) {
}

public record RetrievalRun(
        String strategy,
        String queryId,
        List<RetrievedItem> results,
        long latencyMillis,
        long estimatedCostMicros) {
}

public interface RetrievalStrategy {
    String name();

    RetrievalRun retrieve(EvaluationQuery query);
}
~~~

A runner executes all strategies across the same query set:

~~~java
import java.util.ArrayList;
import java.util.List;

public class RetrievalEvaluationRunner {

    public List<RetrievalRun> evaluate(
            List<EvaluationQuery> queries,
            List<RetrievalStrategy> strategies) {

        List<RetrievalRun> runs = new ArrayList<>();

        for (EvaluationQuery query : queries) {
            for (RetrievalStrategy strategy : strategies) {
                runs.add(strategy.retrieve(query));
            }
        }

        return List.copyOf(runs);
    }
}
~~~

The harness can integrate with Spring AI per strategy:

- Vector-only strategy calls `VectorStore.similaritySearch(SearchRequest)`.
- Rewrite strategy invokes the query rewriter and passes the new query to the retriever.
- Multi-query strategy generates a query list, invokes the retriever per query, and merges IDs.
- Hybrid strategy invokes vector and keyword adapters and applies fusion.
- Rerank strategy takes a fixed candidate set and reorders before recording the run.

Do not put evaluation components into production request paths. Separating the harness enables repeatable runs on data snapshots without affecting users while comparing multiple configurations.

## Computing Metrics from Labeled Results

Example function computing Recall@K for a single query:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class RetrievalMetrics {

    public static double recallAtK(
            List<RetrievedItem> results,
            Set<String> relevantIds,
            int k) {

        if (relevantIds.isEmpty()) {
            return 0.0;
        }

        Set<String> found = new HashSet<>();

        results.stream()
                .limit(k)
                .map(RetrievedItem::documentId)
                .filter(relevantIds::contains)
                .forEach(found::add);

        return (double) found.size() / relevantIds.size();
    }

    public static double reciprocalRank(
            List<RetrievedItem> results,
            Set<String> relevantIds) {

        for (int i = 0; i < results.size(); i++) {
            if (relevantIds.contains(results.get(i).documentId())) {
                return 1.0 / (i + 1);
            }
        }

        return 0.0;
    }
}
~~~

This is a binary metric example suited when you only know whether a `Document` is relevant. If using relevance grades 0–3, implement nDCG with grade-based gains and IDCG. Handle queries with no relevant documents explicitly: report the no-answer group separately or apply an agreed metric convention so zero denominators do not distort averages.

When aggregating results, compute per-query metrics and take the macro average so each question carries equal weight. If you want totals by document volume, report micro metrics separately. Never dump all results into one giant list and compute a single ratio, because queries with many hits will dominate overall results.

## Measuring Answer Quality After Retrieval

Retrieval metrics alone cannot prove end-to-end RAG is better. After locking context budget and the generative model, evaluate:

- **Correctness:** is the answer factually right and aligned with requirements?
- **Groundedness:** are claims supported by the context?
- **Citation validity:** do citation IDs belong to the request's source set?
- **Citation support:** do cited sources actually support the claims?
- **Completeness:** are key parts of the question answered?
- **Abstention quality:** does the system clearly state when the corpus lacks evidence?

You can use automated evaluation via a judge model, but verify with humans on a representative sample, especially for business-critical or high-risk questions. Judge models can also exhibit bias or miss errors. Never use a single composite score to mask wrong citations or unsupported answers.

Keep the generative model and prompt fixed across retrieval configurations being compared. If you change `ChatModel`, prompt, and retrieval strategy together, you cannot determine what caused quality shifts.

## Measuring Latency and Cost

Every technique adds work to the pipeline:

| Technique | Common Additional Cost |
|---|---|
| Rewrite | One extra model call or processing step |
| Multi-query | Multiple retrievals plus merge/deduplicate step |
| Hybrid search | Two search branches or multiple backends |
| Reranker | Scoring each candidate or batch |
| Multi-technique combination | Sequential stages, higher resources, and potentially larger context |

Track at minimum:

- p50, p95, and p99 latency per stage and end-to-end request.
- Number of model calls and search backend calls.
- Input/output tokens for rewrite, rerank, and generation.
- Candidate counts before/after deduplication and reranking.
- Estimated cost based on provider pricing/configuration.
- Timeouts, retries, provider errors, and fallback rates.
- Quality per unit cost, such as queries meeting groundedness criteria per 1,000 requests or per budget unit.

Do not measure average latency alone; p95/p99 reveal the impact on slow requests. With multi-query or parallel search, total time depends on concurrency, backend limits, and tail waiting. Log per-branch timings to pinpoint slowdowns.

Cost should be calculated across the full pipeline, not just call counts. A strategy might trim generation tokens via tighter context while increasing rerank costs; final decisions must weigh total cost against quality.

## Statistical Analysis and Result Confidence

Two configurations must be compared on the same query set for a paired comparison. For each query, compute the metric delta between the new configuration and the baseline. This reduces noise from varying question difficulty.

You can use query-level bootstrapping to estimate confidence intervals for Recall@K, MRR, or nDCG@K differences. With small sample sizes, a few hard queries can swing the mean sharply; report sample sizes and confidence intervals instead of giving a single number.

Check:

- Query counts overall and per group.
- Mean or median paired difference.
- Confidence intervals and run-to-run stability.
- Impact on critical query groups, not just overall averages.
- Proportion of improved, unchanged, and regressed cases.
- Variance due to non-deterministic rewrite/reranker models.

If a technique improves nDCG by 0.01 while doubling p95 latency, weigh whether the gain justifies the user-experience and budget cost. If large gains appear only in a narrow query slice, consider enabling the technique per route rather than globally.

## Controlling Data Leakage and Evaluation Fairness

Evaluation sets must enforce the exact same permission policies as production. Never let tenant A's query find tenant B's `Document` simply because the evaluator runs under an overly privileged service account. Every test query must carry its corresponding scope, and qrels must reference only documents the simulated user is permitted to access.

Prevent evaluation leakage:

- Never optimize prompts on labeled questions/answers and evaluate on that same set without a holdout.
- Split development, validation, and test sets by document or time where appropriate.
- Avoid placing near-duplicate chunks across both train/dev and test sets.
- Version the corpus and qrels so results do not shift silently.
- Never send sensitive content to external judge models or out-of-policy services.
- Anonymize or mask tenant and user identifiers in reports.

For frequently changing data, maintain both a snapshot evaluation set and a recent-query set. Snapshots enable reproducibility; recent sets reflect corpus drift and evolving user queries.

## Evaluation Workflow and Production Rollout Decisions

A practical workflow:

1. Identify the target problem to improve, such as context-lacking follow-ups or identifier-heavy queries.
2. Select query groups and build labeled qrels.
3. Measure the baseline with locked configurations.
4. Enable each technique individually and measure retrieval metrics, answer quality, latency, and cost.
5. Analyze failures and which query groups improved or regressed.
6. Test combinations of techniques backed by complementary hypotheses.
7. Pick the configuration meeting quality targets and budget constraints.
8. Run shadow or canary traffic as appropriate, preserving rollback to baseline.
9. Monitor drift, no-result rates, citations, and costs post-deployment.

Never deploy solely because offline metrics rose. Production traffic may differ from the evaluation set, the corpus may evolve, and providers may update models. Shadow/canary phases verify real-world latency, errors, and behavior before scaling up.

## Common Mistakes

**Comparing final answers solely by feel.** You cannot tell whether retrieval improved or the model simply rephrased differently. Measure retrieval and generation metrics separately.

**Changing multiple components at once.** Improvements cannot be attributed to rewrite, multi-query, hybrid, or reranker. Use a baseline and controlled ablations.

**Measuring only Precision@K.** Top results may look clean while missing substantial evidence. Track Recall@N and ranking metrics too.

**Evaluating a reranker without fixing the candidate set.** Fails to separate retrieval impact from reranking impact. Use the exact same candidate pool when comparing.

**Counting Document volume instead of recall.** More results may just mean duplicates or noise. Measure unique relevant IDs and qrels.

**Summing raw vector and BM25 scores directly.** The two scores can sit on different scales. Use rank fusion or calibrated normalization methods.

**Ignoring query drift in rewrite/multi-query.** Rewritten queries can alter intent or drop identifiers. Measure preservation and slice-level checks.

**Skipping p95 latency and cost.** A technique may lift quality while making the system too slow or expensive. Monitor per stage and full pipeline.

**Tuning continually on the test set.** Results grow artificially optimistic from overfitting. Keep an untouched holdout for final decisions.

**Failing to preserve corpus and configuration snapshots.** Results become impossible to reproduce. Version indexes, models, prompts, qrels, and parameters.

## Takeaways

Evaluating rewrite, multi-query, hybrid search, and rerankers requires a reproducible baseline, a labeled question set, and isolated experiments before testing combinations. Use Recall@N and candidate coverage to measure evidence discovery; Precision@K, MRR, and nDCG@K to measure ranking quality; and then evaluate groundedness, citations, latency, and end-to-end cost. Rewriting must preserve intent, multi-query must increase unique evidence, hybrid search must combine signals properly, and rerankers can only reorder candidates already retrieved. Choose techniques based on the query slices they improve, verify via paired comparisons, and roll out with observability instead of optimizing a single metric blindly.
