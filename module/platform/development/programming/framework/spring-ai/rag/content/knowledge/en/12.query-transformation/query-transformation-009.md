# Comparing Retrieval from Original vs. Transformed Queries

In a **SPRING_AI_RAG** application, query transformation can standardize phrasing, clarify conversational references, expand synonyms, or decompose a complex question into multiple queries. These modifications only have value when they help the system find better-matched evidence while still answering the original intent. Therefore, you must directly measure the impact of the transformed query against the original query on the same document set.

A reliable comparison must hold all other factors constant: index, embedding model, filters, metrics, top-k, and evaluation method. If you change queries, chunking, embeddings, or rerankers simultaneously, it becomes impossible to tell whether improvements came from query transformation or from another change.

This lesson explains how to build a paired benchmark between original and transformed queries, interpret retrieval metrics, inspect effects on the final answer, and decide when to use transformation in a Spring AI pipeline.

## 1. Goal of the Comparison

Suppose a user asks:

“And in production, what is the log retention period?”

Earlier in the conversation, the user discussed the payment system. A rewritten query might be:

“What is the log retention period of the payment system in the production environment?”

The rewritten sentence incorporates confirmed context and can help retrieval find more specific documents. However, there is also a risk: if the earlier conversation covered multiple systems or the user changed topics, adding “payment system” could narrow or shift the scope incorrectly.

A benchmark must answer these questions:

- Does the transformed query retrieve more correct evidence?
- Is key evidence ranked higher?
- Does noise, wrong-entity, wrong-version, or wrong-scope retrieval increase?
- For already-clear questions, does transformation degrade quality?
- Is the final answer more accurate, complete, and better cited?
- Does the improvement justify the added latency, tokens, and cost?

Never assume by default that a transformed query outperforms the original question. The original question is the baseline reflecting the user's actual input; transformation is a strategy that must be proven with data.

## 2. Designing a Paired Comparison

For each question in the evaluation set, run retrieval at least twice:

- **A — Original query:** uses the original question after mandatory surface-form handling, without the rewriting or expansion being evaluated.
- **B — Transformed query:** uses the query produced by the transformation technique under test, such as query rewriting.

Both runs must use the exact same chunk set, index version, and retrieval configuration. When evaluating rewriting alone, do not add multi-query expansion to branch B. If you want to evaluate expansion, create a separate experiment because query count and result-merging logic also affect retrieval.

The benchmark can be represented as:

```mermaid
flowchart TD
    A["Question set and ground-truth evidence"] --> B["Keep original question"]
    A --> C["Transform question"]
    B --> D["Retrieval A"]
    C --> E["Retrieval B"]
    D --> F["Evaluate against same ground-truth evidence"]
    E --> F
    F --> G["Compare metrics per question"]
    G --> H["Evaluate answer and cost if needed"]
```

Paired comparison reduces the impact of varying question difficulty. Each question has corresponding A and B results, allowing you to observe where transformation improved or degraded retrieval on that exact question.

### 2.1. Which Factors Should Be Held Constant?

| Factor | How to Control |
|---|---|
| Corpus and source documents | Use the same document snapshot |
| Chunking | Same chunk IDs, size, overlap, and metadata |
| Embedding model | Same model and version |
| Embedding profile | Same normalization and vector generation method |
| Vector store/index | Same collection, index generation, and metric |
| Metadata filters | Same tenant, permissions, version, and scope |
| Top-k | Use the exact same value in the comparison |
| Similarity threshold | Use the exact same threshold and score convention |
| Reranker | Disabled on both branches or identical configuration on both |
| Post-retrieval | Same deduplication, context selection, and limits |
| Ground-truth labels | Same set of accepted chunks or evidence |
| Measurement | Same formulas and rules for handling empty results |

If the goal is measuring rewriting's impact on vector retrieval, you can disable the reranker to isolate query impact on initial search. Then run a second benchmark with the exact same reranker enabled in both branches to evaluate the full pipeline.

### 2.2. Saving Transformation Outputs

Do not store only the final query. Each sample should retain:

- Original question.
- Permitted conversation context used.
- Normalized query.
- Rewritten query.
- Transformation type and transformer version.
- Transformation reason or unchanged/clarification-required status.
- Intent fields before and after transformation.

Saving transformed queries makes the benchmark reproducible. Calling a chat model to rewrite on every benchmark run can cause outputs to vary due to model updates, prompts, or nondeterminism. When evaluating retrieval, freeze the transformation output per sample. If you want to measure transformer stability, run repeated trials separately and measure variance across runs.

## 3. Building the Evaluation Dataset and Ground-Truth Evidence

Comparison quality depends on the question set and evidence labels. A dataset containing only easy, unambiguous, always-answerable questions will fail to reveal query transformation risks.

### 3.1. What Labels Should Each Question Have?

An evaluation record should store:

| Field | Meaning |
|---|---|
| `question_id` | Stable identifier for the question |
| `original_query` | Verbatim original question |
| `conversation_context` | Context slice needed to understand history-dependent questions |
| `transformed_query` | Transformed query |
| `intent_label` | Request type such as lookup, comparison, verification, or listing |
| `required_constraints` | Negations, numbers, time, versions, environment, and conditions |
| `gold_evidence_ids` | Chunks capable of supporting the answer |
| `required_facets` | Facets that must be retrieved for multi-part questions |
| `answerable` | Whether sufficient evidence exists in the corpus |
| `expected_scope` | Permitted tenant, product, document type, or scope |
| `reference_answer` | Reference answer or evaluation criteria |

Evidence labels should be verified by domain experts. Multiple alternative chunks may support the same claim; it is not necessary for only one ID to be considered valid.

### 3.2. Including Diverse Question Types

The benchmark dataset should cover these categories:

- **Clear questions:** complete entity and scope, requiring no rewriting.
- **Conversation-dependent questions:** using “it”, “the other case”, “that version”.
- **Questions with abbreviations or typos:** transformation can standardize phrasing.
- **Questions using different terminology from docs:** needing synonyms or equivalent phrasing.
- **Multi-condition questions:** containing negations, exceptions, numbers, units, or timestamps.
- **Multi-part questions:** requiring evidence from multiple sections or documents.
- **Ambiguous questions:** needing clarification instead of guessing.
- **Unanswerable questions in the store:** requiring detection of missing evidence.
- **Questions with semantically close but out-of-scope docs:** different tenant, environment, entity, or version.

Break down results by question category. Query rewriting may greatly benefit conversation-dependent questions while being unnecessary for clear questions. A single dataset-wide average can mask these two opposing trends.

### 3.3. Defining Ground-Truth Evidence for Multi-Part Questions

For example, “Compare log retention periods for production and staging, and state exceptions for customer data” has three facets:

1. Production log retention period.
2. Staging log retention period.
3. Exceptions for customer data.

You can assign a set of evidence chunks to each facet. During evaluation, in addition to having at least one relevant chunk in top-k, check the proportion of facets covered. A transformed query that finds production documents while missing staging and exceptions still fails to satisfy the full question.

## 4. Retrieval Evaluation Metrics

No single metric captures full quality. Measure evidence recall, proportion of useful results, and ranking position.

### 4.1. Recall@k

Recall@k measures the fraction of ground-truth evidence found in the top-k:

```text
Recall@k = count of ground-truth evidence items in top-k
           / total ground-truth evidence items
```

For example, a question has 4 chunks labeled as acceptable evidence. If top-5 retrieves 3 of those chunks, Recall@5 is 3/4 = 0.75.

For questions with multiple alternative evidence sets, define the appropriate formula clearly: either fraction of gold chunks found, or fraction of questions with at least one sufficient evidence set. Never mix both calculations in the same report.

### 4.2. Precision@k

Precision@k measures the fraction of top-k results judged relevant:

```text
Precision@k = count of relevant results in top-k
              / actual number of returned results
```

If the system returns only 3 results and all 3 are relevant, Precision@5 using actual returned count as the denominator is 1.0. Some benchmarks fix the denominator as k; choose a convention and state it explicitly. When top-k may return fewer than k results due to a threshold, state the calculation method for fair comparison.

### 4.3. MRR

Mean Reciprocal Rank (MRR) evaluates the position of the first correct result:

```text
Reciprocal Rank = 1 / rank of the first correct result
MRR = mean Reciprocal Rank across questions
```

If the first evidence item appears at rank 1, reciprocal rank is 1. If at rank 4, it is 0.25. MRR is useful when applications typically need one direct passage, though it does not fully reflect coverage of multiple pieces of evidence.

### 4.4. nDCG

Normalized Discounted Cumulative Gain (nDCG) evaluates ranking quality and supports graded relevance levels. Highly relevant results near the top contribute more than results lower down.

nDCG is suitable when chunks vary in usefulness, such as:

- 3: directly supports the conclusion.
- 2: contains conditions or important supporting evidence.
- 1: topically related but only indirectly helpful.
- 0: irrelevant or wrong scope.

Align labeling guidelines among evaluators. Never assign high relevance merely because a passage shares many keywords with the question.

### 4.5. Evidence Coverage and Scope Error

For multi-part questions, add these metrics:

- **Facet coverage:** fraction of mandatory facets with evidence in the result set.
- **Answerable question hit rate:** fraction of answerable questions where retrieval finds at least one sufficient evidence set.
- **Wrong-scope rate:** fraction of results with the wrong entity, tenant, environment, or version.
- **Stale evidence rate:** fraction of results from expired documents.
- **No-answer retrieval behavior:** fraction of unanswerable questions that still yield misleading result sets.

These metrics catch cases where a transformed query boosts general relevance scores while harming scope precision.

## 5. Measuring Change Between Both Branches

For each question, compute the metric for branch A and branch B, then take the difference:

```text
Delta(metric) = metric(transformed) - metric(original)
```

For example:

| Question | Original Recall@5 | Transformed Recall@5 | Delta |
|---|---:|---:|---:|
| Q-001 | 0.50 | 1.00 | +0.50 |
| Q-002 | 1.00 | 1.00 | 0.00 |
| Q-003 | 0.75 | 0.50 | -0.25 |
| Q-004 | 0.00 | 0.50 | +0.50 |

This table shows transformation can help some questions while degrading others. Inspect every regression case, especially when the root cause involves dropped negations, conditions, entities, or versions.

Reports should include:

- Mean and median scores for each branch.
- Mean delta and per-question delta distribution.
- Percentages of questions improved, unchanged, and degraded.
- Results broken down by question category.
- Count of critical errors caused by wrong scope or altered intent.
- Confidence intervals if dataset size and sampling methodology support them.

When comparing statistically, prefer paired methods because both results come from the same question. You can use per-question bootstrapping to estimate confidence intervals for the delta. Do not treat chunks within the same question as independent observations since they depend on the same query.

## 6. Evaluating Intent Preservation Before Evaluating Retrieval

A rewritten query may raise Recall@k and still be wrong if it retrieves documents for an altered intent. Therefore, the benchmark should include a semantic preservation gate before or alongside retrieval evaluation.

Check these fields:

| Semantic Field | What to Compare |
|---|---|
| Intent | Inquiry, comparison, verification, listing, or explanation |
| Entity | Correct product, data type, system, or subject |
| Polarity | Negation/affirmation |
| Condition | Conditions and exceptions |
| Scope | Tenant, environment, user group, and document scope |
| Temporal | Dates, time intervals, before/after relations |
| Numeric | Numbers, units, bounds, and operators |
| Version | Software or document version |
| Output requirement | Table, list, brief answer, or other format |

You can compute preservation rates per field. However, critical errors such as changing the tenant, dropping negations, or altering limits must be reported separately and can be treated as disqualifying criteria for that transformed query in benchmark acceptance.

A rewriting model must never be rewarded merely for retrieving more results after accidentally broadening scope. Retrieval quality and intent preservation are both mandatory criteria.

## 7. Evaluating the Final Answer

Retrieval is only part of the pipeline. To determine whether transformation improves the real user experience, run an end-to-end evaluation.

For each question, use the respective retrieval results of A and B while keeping constant:

- Chat model and version.
- System prompt and template.
- Evidence ordering strategy.
- Context budget and truncation/compression policy.
- Citation mapping and validation mechanism.
- Generation parameters, including temperature if set.
- Refusal policy when evidence is insufficient.

Measure these criteria:

| Criterion | Evaluation Question |
|---|---|
| Correctness | Does the answer match the reference answer? |
| Groundedness | Are claims supported by the evidence? |
| Completeness | Are all facets, conditions, and exceptions included? |
| Citation accuracy | Do citations point to valid sources and support the claims? |
| Abstention quality | Does the model properly abstain when evidence is insufficient? |
| User task success | Does the answer satisfy the requested type and format? |

If branch B has higher Recall@k yet lower answer correctness, examine context selection, chunk ordering, conflicting sources, or prompts. If retrieval did not change yet the answer changed, an unfixed generation variable may exist.

For unanswerable questions, verify whether both branches recognize the lack of evidence. Never reward an answer that guesses right by accident without supporting sources.

## 8. Benchmark Example in Java and Spring AI

Spring AI provides `VectorStore` and `SearchRequest` for querying documents. You can use the exact same retrieval function for both query strings to minimize configuration differences.

### 8.1. Defining Benchmark Models

The records below are application-defined:

```java
public record RetrievalCase(
        String questionId,
        String originalQuery,
        String transformedQuery,
        Set<String> goldChunkIds,
        Map<String, Set<String>> requiredFacets,
        boolean answerable) {
}

public record RetrievalRun(
        String questionId,
        String variant,
        List<Document> results,
        long latencyMillis) {
}
```

`goldChunkIds` holds chunks confirmed by evaluators. `requiredFacets` supports evaluating multi-part questions, where each facet needs one or more supporting chunks.

### 8.2. Running Both Queries with Identical Configuration

```java
public RetrievalRun retrieve(
        RetrievalCase testCase,
        String variant,
        String query,
        VectorStore vectorStore) {

    long startedAt = System.nanoTime();

    SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(10)
            .build();

    List<Document> results =
            vectorStore.similaritySearch(request);

    long latencyMillis =
            (System.nanoTime() - startedAt) / 1_000_000;

    return new RetrievalRun(
            testCase.questionId(),
            variant,
            results,
            latencyMillis);
}
```

Running baseline and transformed:

```java
RetrievalRun originalRun = retrieve(
        testCase,
        "original",
        testCase.originalQuery(),
        vectorStore);

RetrievalRun transformedRun = retrieve(
        testCase,
        "transformed",
        testCase.transformedQuery(),
        vectorStore);
```

The example above intentionally keeps `topK` identical. If your system requires filters, metrics, or thresholds, apply the exact same configuration to both branches. Method names and how filters/scores are represented may vary across Spring AI versions and vector stores.

In production benchmarks, do not call both branches in a fixed order if the system is sensitive to load or caching. Alternate execution order per sample or run under controlled load while recording cache state and latency. For exact comparisons, persist raw results and configuration for every run.

### 8.3. Illustrative Recall@k Calculation

```java
static double recallAtK(
        List<Document> results,
        Set<String> goldChunkIds,
        int k) {

    if (goldChunkIds.isEmpty()) {
        return 0.0;
    }

    Set<String> retrievedIds = results.stream()
            .limit(k)
            .map(Document::getId)
            .collect(Collectors.toSet());

    long hits = goldChunkIds.stream()
            .filter(retrievedIds::contains)
            .count();

    return (double) hits / goldChunkIds.size();
}
```

This illustrative function assumes each question has a single set of gold chunk IDs and stable `Document` IDs. If multiple alternative chunk sets can answer the same question, adapt the evaluation function for alternative label sets rather than treating every gold chunk as mandatory.

### 8.4. Saving Reproducible Results

Each run should persist:

- Benchmark run ID.
- Question ID and variant.
- Query text or a secure reference to the query.
- Retriever configuration and index generation.
- Ordered list of document/chunk IDs.
- Scores and metric if provided by the adapter.
- Latency, result count, and errors.
- Transformer, embedding model, and vector store versions.

The examples above illustrate benchmark organization rather than complete code for every adapter. Score extraction APIs, filter expressions, and `SearchRequest` must be checked against your specific Spring AI version. If a vector store returns scores under its own convention, record both the metric name and ranking direction to avoid misinterpretation.

## 9. Controlling Bias in Benchmarks

A sound benchmark must minimize factors that skew comparisons unfairly.

### 9.1. Avoiding Evaluation Set Leakage

Do not repeatedly tune rewriting prompts against the same test questions and then report results on that exact set as final performance. Split data into:

- **Development set:** used to design and refine transformations.
- **Validation set:** used to select configurations.
- **Test set:** held out strictly for final evaluation.

When documents change, record the corpus snapshot. Never evaluate retrieval on a newer snapshot against evidence labels created from an older version without tracking the change.

### 9.2. Avoiding Changing Multiple Variables at Once

If branch B uses query rewriting, a larger top-k, and a new reranker, you cannot attribute gains to rewriting. Isolate experiments:

1. Original query vs. normalized query.
2. Normalized query vs. rewritten query.
3. Single rewritten query vs. query expansion.
4. With and without reranker, holding queries fixed.

This isolation reveals each technique's individual contribution and associated cost.

### 9.3. Controlling Nondeterminism and Caching

Chat models used for rewriting can produce varying outputs across runs. Save rewriting outputs along with model/prompt versions. When evaluating retrieval, reuse the saved outputs.

Caching can also skew latency. If measuring latency, decide explicitly between cold-cache and warm-cache testing and apply the same rule to both branches. Never compare one cached branch against an uncached branch.

### 9.4. Evaluating by Subgroups, Not Just Averages

Report results by question type, language, length, ambiguity level, condition count, and answerability. A transformation may improve short conversation-dependent queries while hurting technical queries containing identifiers.

Inspect these cases individually:

- Dropped negations or altered conditions.
- Altered numbers, dates, or versions.
- Added unconfirmed entities.
- Retrieving documents from the wrong tenant or permission scope.
- Unanswerable questions where transformation fabricates a false premise.

A severe security error or intent shift must never be hidden behind a higher average Recall@k.

## 10. Reading Results and Deciding Whether to Enable Transformation

Results can be categorized as follows:

| Observed Result | Interpretation | Suggested Decision |
|---|---|---|
| Recall, ranking, and answer quality all rise; zero intent errors | Transformation helps this category | Enable for the corresponding question group |
| Recall rises while Precision drops sharply | Finds more evidence alongside heavy noise | Tune rewriting, filters, or post-retrieval |
| Retrieval improves yet answer quality stays flat | Context or generation fails to leverage evidence | Inspect context assembly, prompts, and citations |
| Only conversation-dependent questions improve | Benefit is conditional on question type | Rewrite only when unresolved references are detected |
| Clear questions degrade | Transformation is unnecessary or distorts queries | Keep original queries for this group |
| Negation, scope, or permission errors occur | Severe risk | Reject the faulty transformation branch |
| Quality unchanged while latency/cost rises | Gains do not justify cost | Keep baseline or gate conditionally |

Transformation does not need to run for every request. Use a lightweight classifier or deterministic rules to detect conversation-dependent questions, formatting flaws, or multi-facet queries. For already-clear questions, sending verbatim queries is usually cheaper and avoids needless distortion risk.

## 11. Post-Deployment Monitoring

Offline benchmark quality can differ from production traffic. After deployment, monitor operational metrics and periodically sample traffic for quality evaluation.

Monitor:

- Proportion of requests rewritten, normalized, expanded, or kept unchanged.
- Proportion of transformations rejected due to intent drift.
- Rate at which users rephrase or repeat questions.
- Chunk count, score distributions, and Recall@k on periodic evaluation sets.
- Rate of answers with valid citations.
- Rate of insufficient evidence and abstentions.
- Latency, tokens, and cost introduced by transformation.
- Errors by question group, language, and business domain.

Do not log full sensitive question text or document content in telemetry. Use IDs, hashes, or masked records alongside appropriate access controls and retention policies.

Whenever you change the chat model, prompt, terminology glossary, embedding model, or corpus, re-run the benchmark. Past results do not guarantee the transformer still behaves well on new data and query distributions.

## 12. Checklist for Benchmarking Original vs. Transformed Query Retrieval

- [ ] A representative question set includes clear, ambiguous, conversation-dependent, and unanswerable questions.
- [ ] Every question has ground-truth evidence labels and required facets.
- [ ] Transformation outputs are persisted for reproducibility.
- [ ] Both branches use identical corpus, index, embeddings, filters, metrics, and top-k.
- [ ] Reranker and post-retrieval settings are held identical or evaluated separately.
- [ ] Recall@k, Precision@k, MRR, and nDCG are computed under documented conventions.
- [ ] Facet coverage, wrong-scope rate, and stale evidence rate are measured.
- [ ] Preservation of intent, negations, numbers, and conditions is verified.
- [ ] Answer correctness, groundedness, completeness, and citation accuracy are evaluated.
- [ ] Latency, tokens, and cost are measured per branch.
- [ ] Results are analyzed both by question category and in pairs.
- [ ] Test sets are kept strictly held out and benchmarks are reproducible.
- [ ] Zero critical errors occur regarding tenant, access rights, or intent drift.

Comparing retrieval from original versus transformed queries determines whether query transformation genuinely improves evidence quality. By benchmarking in pairs, holding other factors constant, checking intent preservation, and evaluating final answers, development teams can apply transformation precisely where it adds value while controlling costs and avoiding changing the user's question meaning.
