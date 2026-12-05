# Precision@K, Recall@K, and Their Meaning on Labeled Datasets

In Retrieval-Augmented Generation (RAG), a retriever takes a question and returns a ranked list of documents or chunks. To know whether that list truly contains the required evidence, you must evaluate it against a set of questions labeled by humans for relevance. Two foundational metrics are **Precision@K** and **Recall@K**: one tells you how many of the top K results are relevant; the other tells you what fraction of all known relevant documents was found.

These two metrics help answer concrete operational questions: do the top 5 contain too many noisy chunks, is the retriever missing critical clauses, does increasing `topK` help gather enough evidence, or does an embedding model change improve retrieval across real query groups? They measure the quality of the retrieved list, not the final LLM-generated answer quality directly.

## 1. Retrieval Evaluation Requires a Labeled Dataset

A P@K/R@K measurement requires three components:

1. **Query set:** a collection of questions representative of real search needs.
2. **Relevance judgments (qrels):** labels indicating which documents or chunks are relevant to each question and to what degree.
3. **Run:** the result list returned by a retriever for each query, with explicit ranking.

For example, for the question “What is the account lock deadline after an employee leaves?”, a chunk discussing the offboarding policy and explicitly stating the deadline can serve as direct evidence. A chunk merely explaining IAM concepts is topically related but does not answer the question. A chunk about provisioning access for new hires is irrelevant to the query's intent.

You cannot compute meaningful Precision@K or Recall@K simply by glancing at search results and judging by feel. You need independent reference labels, consistent labeling rules, and versioning of the evaluation dataset.

## 2. Definition of Precision@K

**Precision@K (P@K)** is the proportion of relevant results within the top K positions of the ranked list.

\[
P@K(q)=\frac{|TopK(q)\cap Rel(q)|}{K}
\]

Where:

- `q` is a query.
- `TopK(q)` is up to the first K results returned by the retriever, after applying the chosen deduplication rule.
- `Rel(q)` is the set of items labeled relevant for that query.
- The numerator is the count of relevant results appearing in the top K.
- The denominator is K under the fixed P@K convention used in this lesson.

P@K ranges from 0 to 1. Higher values mean the top list generally contains fewer irrelevant results.

Example: if 4 out of the top 5 chunks are labeled relevant:

\[
P@5=\frac{4}{5}=0.8
\]

This means 80% of the slots in the top 5 are relevant results according to the active label set. It does not mean the system has found 80% of all relevant evidence.

### When the retriever returns fewer than K results

Under the fixed convention here, the denominator remains K. If you request top 5 but the backend returns only 3 results, two relevant results yield `P@5 = 2/5 = 0.4`. The two unreturned slots count as slots without relevant results. Some libraries or reports use the actual number of returned results as the denominator (`min(K, returned result count)`). Both conventions occur in practice; state yours explicitly and apply it consistently when comparing systems.

## 3. Definition of Recall@K

**Recall@K (R@K)** is the proportion of relevant documents found in the top K relative to the total number of relevant documents labeled for the query.

\[
R@K(q)=\frac{|TopK(q)\cap Rel(q)|}{|Rel(q)|}
\]

The denominator is the number of relevant items in the query's qrels, not K. Recall@K also ranges from 0 to 1 whenever the query has at least one labeled relevant item.

Example: qrels identify 8 relevant chunks in the corpus. The retriever finds 6 chunks in the top 10:

\[
R@10=\frac{6}{8}=0.75
\]

The retriever found 75% of the relevant chunks recorded in the label set. The remaining two chunks have not appeared in the top 10.

If `Rel(q)` is empty, Recall@K is undefined because the denominator is 0. Do not silently assign 0 without stating a convention. Report the count of queries without relevant items and explicitly decide whether to include them in macro Recall. If qrels are incomplete, an empty `Rel(q)` may simply mean no evidence has been labeled yet.

## 4. Example Calculation of P@K and R@K

Suppose an evaluation set has query `Q-01`. Domain experts identified 5 relevant chunks:

```text
Rel(Q-01) = {D1, D3, D5, D8, D9}
```

The retriever returns this ranking:

| Rank | Chunk ID | Labeled Relevant? |
|---:|---|---|
| 1 | D3 | Yes |
| 2 | D2 | No |
| 3 | D1 | Yes |
| 4 | D7 | No |
| 5 | D4 | No |
| 6 | D5 | Yes |
| 7 | D8 | Yes |
| 8 | D6 | No |
| 9 | D9 | Yes |
| 10 | D10 | No |

| Cutoff | Relevant Count | Precision@K | Recall@K |
|---:|---:|---:|---:|
| 1 | 1 | 1/1 = **1.00** | 1/5 = **0.20** |
| 3 | 2 | 2/3 = **0.67** | 2/5 = **0.40** |
| 5 | 2 | 2/5 = **0.40** | 2/5 = **0.40** |
| 10 | 5 | 5/10 = **0.50** | 5/5 = **1.00** |

At `K=1`, the first result is highly accurate but captures only a small fraction of the evidence. At `K=10`, the retriever finds all 5 relevant chunks at the cost of bringing noisy results into the list. Thus, P@K and R@K describe two different dimensions.

## 5. Implications When Choosing K

K defines the size of the top slice of the list that the system cares about. In RAG, K often corresponds directly to the number of candidate chunks passed to post-processing or context augmentation.

| Goal | Metric to Watch | Meaning |
|---|---|---|
| Keep context compact, reduce noisy chunks | P@K | Out of the chunks going into the prompt, how many are relevant? |
| Minimize missed evidence | R@K | Are most required chunks found within the top K? |
| Need both precision and coverage | P@K and R@K together | Inspect trade-offs when changing K, thresholds, or retrievers |

P@K is typically important when the context window or token budget is tight. R@K is critical when the answer requires synthesizing multiple pieces of evidence, such as questions involving multiple conditions, multiple clauses, or multiple workflow steps.

### How P@K and R@K change with K

- As K increases, Recall@K does not decrease if the list is a deduplicated ranking and the label set is fixed: results in a smaller top K remain inside a larger top K.
- Precision@K may increase or decrease as K grows, because newly included positions may be relevant or irrelevant.
- High P@1 does not guarantee high R@10; the top result may be right while much other evidence is missed.
- High R@10 does not guarantee high P@5; gathering enough evidence may require tolerating many noisy chunks.

Do not pick K based on a single sample query. Measure across a diverse query set while accounting for context budget, latency, and downstream cost.

## 6. Relevance Judgments: What Counts as Relevant?

In RAG, “relevant” should be defined by retrieval goals. A passage on the same topic does not necessarily contain usable evidence to answer. If evaluation relies solely on topic matching, a retriever can achieve high P@K while the LLM still fails to find the answer.

A graded relevance scale can be used:

| Grade | Label | Interpretation in RAG |
|---:|---|---|
| 0 | Not relevant | Does not support the question and contributes no needed evidence |
| 1 | Topically related | Same topic or background, but lacks direct evidence for the query's intent |
| 2 | Partial evidence | Supports part of the answer or one facet of a multi-part question |
| 3 | Direct evidence | Directly answers or clearly supports a required claim |

P@K and R@K are fundamentally binary metrics. With the scale above, publish the threshold converting grades into relevant. For example, `grade >= 2` counts as relevant; grades 0 and 1 count as non-relevant for that metric. If a product considers grade 1 background docs useful, you can choose `grade >= 1`, but the results cannot be compared directly against a set using threshold 2.

No single threshold fits every domain. The evaluation team must illustrate with examples what qualifies as sufficient evidence, especially for legal, security, technical, and multi-source questions.

## 7. Qrels and Dataset Structure

Qrels (query relevance judgments) store relationships between queries and evaluated items. They can be represented in a table:

| query_id | item_id | grade | note |
|---|---|---:|---|
| Q-01 | D1 | 3 | Directly states the 4-hour deadline |
| Q-01 | D3 | 2 | States the condition starting the timer |
| Q-01 | D5 | 3 | Describes administrator responsibilities |
| Q-01 | D8 | 2 | States exceptions for legal hold accounts |
| Q-01 | D9 | 2 | Confirms audit log retention requirements |
| Q-01 | D2 | 0 | Same IAM topic but covers provisioning new access |

A simple data layout can consist of three files:

**`queries.csv`** — evaluation questions:

```csv
query_id,query_text,query_type,language,expected_scope
Q-01,"What is the account lock deadline after an employee leaves?",policy_lookup,en,offboarding
Q-02,"What are the causes and fixes for error code AUTH-401?",exact_identifier,en,authentication
```

**`qrels.csv`** — relevance labels:

```csv
query_id,item_id,grade,judge_id,note
Q-01,D1,3,J01,"Directly states the deadline"
Q-01,D3,2,J02,"States start condition"
Q-01,D5,3,J01,"States responsible role"
Q-02,D18,3,J02,"Contains exact AUTH-401 code"
```

**`run.csv`** — results from a retriever version:

```csv
run_id,query_id,rank,item_id,score,retriever_version
embedding-v4,Q-01,1,D3,0.91,embedding-v4
embedding-v4,Q-01,2,D2,0.88,embedding-v4
embedding-v4,Q-01,3,D1,0.86,embedding-v4
```

In a real benchmark, qrels must store grade 0 items as well, not just relevant ones. This distinguishes “evaluated and irrelevant” from “not yet evaluated”.

## 8. Designing a Representative Query Set

A query set containing only easy questions or phrasing copied verbatim from document headings produces optimistic evaluation results. The query set must reflect how users actually ask questions and where retrieval typically fails.

It should include:

- Naturally phrased questions and questions using exact document terminology.
- Questions containing error codes, class names, versions, policy numbers, or rare keywords.
- Questions using synonyms, abbreviations, typos, or phrasing differing from sources.
- Vietnamese queries with diacritics, without diacritics, and mixing English terms.
- Multi-part questions requiring evidence from multiple chunks or multiple documents.
- Questions requiring specific conditions, exceptions, deadlines, numbers, or scopes.
- Questions without an answer in the knowledge base.
- Questions with filters by tenant, status, version, or access permissions.

Each query should have a stable `query_id`, original question, language, intent group, expected filters, and query version if modified. Do not regenerate the query set after each retriever trial in a way that drops hard queries.

## 9. Consistent Labeling Rules

Metric quality is capped by qrels quality. Before labeling, write guidelines so two evaluators interpret “relevant” in the same way.

A labeling process can include:

1. Define the evaluation unit as either chunk or source document.
2. Read the question and required evidence criteria.
3. Read the entire candidate item before labeling, not just the title or similarity score.
4. Choose the grade per the agreed rubric.
5. Write a brief rationale for grades 0, 1, and ambiguous cases.
6. Have at least two people label independently for an important subset of the dataset.
7. Measure agreement, analyze disagreements, and adjudicate via a domain expert.
8. Save the qrels version along with annotators, labeling date, and guideline version.

When two people disagree, do not silently pick the higher or lower grade. Determine whether the disagreement stems from unclear guidelines, conflicting documents, or differing domain knowledge. You can use Cohen's kappa or weighted kappa for categorical labels when conditions apply; for multi-level labels, weighted kappa captures the magnitude of grade differences better than raw agreement percentage.

## 10. Chunk-Level vs. Document-Level Evaluation

In RAG, retrievers usually return chunks, while end users care about source documents. Choose the evaluation unit aligned with your goal:

| Unit | Labeling Approach | Question Answered |
|---|---|---|
| Chunk-level | `item_id` is `chunkId` | Do the specific passages contain the needed evidence? |
| Document-level | `item_id` is `sourceId` or `documentId` | Were the appropriate source documents found? |

A document may have 20 chunks. If 5 chunks from the same document appear in the top 10, a chunk-level metric may count all 5 if they genuinely represent distinct evidence units. Document-level metrics typically collapse chunks into a single `sourceId` and keep that source's best rank before computing P@K/R@K.

Do not mix document-level qrels with chunk-level runs. IDs must share the same namespace and definition. If the RAG goal is finding exact passages to inject into context, chunk-level is usually appropriate. If the goal is discovering source documents or building a document-grouped results UI, document-level may be better suited.

## 11. Unjudged Documents and Incomplete Qrels

An item missing from qrels is not necessarily irrelevant. It may simply not have been evaluated yet. This matters when the corpus is far larger than the number of human-labeled documents.

Distinguish three states:

- **Relevant:** evaluated and scored above the relevance threshold.
- **Non-relevant:** evaluated and scored below the threshold.
- **Unjudged:** not yet labeled.

If you treat every unjudged item as non-relevant, P@K may be underestimated when top K contains good unlabeled evidence. Recall@K may also be overestimated if qrels omit many relevant documents from the denominator.

In benchmarks with complete qrels for a fixed corpus, unreturned or confirmed non-relevant items can be treated as non-relevant. With qrels built from pooling or incomplete label sets, report the count of unjudged items in top K and interpret metrics as estimates relative to current labels.

### Pooling to expand qrels

A practical approach is taking the union of top N results from multiple systems (BM25, vector search, hybrid, reranker), then presenting the deduplicated list to experts for evaluation. This is called pooling. It helps qrels cover a wider variety of results than taking output from a single retriever.

Pooling can still bias toward systems that participated in creating the pool. A new system may discover relevant items outside the pool that end up treated as unjudged. Periodically expand the pool, sample additional items from the corpus, and label new findings.

## 12. Macro Average and Micro Average

Metrics are first computed per query. When you need a single summary number for the entire set, choose an averaging method.

### Macro average

Macro average takes the arithmetic mean of per-query scores:

\[
Macro\ P@K=\frac{1}{|Q|}\sum_{q\in Q}P@K(q)
\]

\[
Macro\ R@K=\frac{1}{|Q'|}\sum_{q\in Q'}R@K(q)
\]

`Q` is the set of queries included in the P@K calculation. `Q'` is the set of queries with at least one labeled relevant item, since Recall is undefined when the denominator is 0.

Macro average gives every query equal weight. A rare query and a common query contribute equally to the overall score.

### Micro average

Micro average sums hits first before dividing:

\[
Micro\ P@K=\frac{\sum_q hits_q}{K\cdot |Q|}
\]

\[
Micro\ R@K=\frac{\sum_q hits_q}{\sum_q |Rel(q)|}
\]

Micro average causes queries with more relevant documents or more results to contribute more heavily. It is useful when measuring overall item-volume performance, but it can mask poorly performing query groups.

In retrieval reports, publish macro P@K/R@K as primary results and supplement with per-query-type breakdowns or micro averages when justified. Never compare a macro figure against a micro figure without labeling them.

## 13. Computing Metrics in Java

The example below implements binary metrics from ranked item IDs and qrels shaped as `itemId -> grade`. The function preserves first-occurrence order when deduplicating, takes the unique top K, and uses a fixed P@K denominator of K.

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import java.util.Set;

public record RetrievalMetricResult(
    int k,
    int hits,
    int relevantCount,
    int returnedUniqueCount,
    int unjudgedInTopK,
    double precisionAtK,
    OptionalDouble recallAtK
) {}

public final class RetrievalMetrics {

    private RetrievalMetrics() {}

    public static RetrievalMetricResult evaluate(
        List<String> rankedItemIds,
        Map<String, Integer> qrels,
        int k,
        int relevanceThreshold
    ) {
        if (k <= 0) {
            throw new IllegalArgumentException("k must be greater than zero");
        }
        if (relevanceThreshold <= 0) {
            throw new IllegalArgumentException("threshold must be greater than zero");
        }

        Set<String> relevantIds = qrels.entrySet().stream()
            .filter(entry -> entry.getValue() >= relevanceThreshold)
            .map(Map.Entry::getKey)
            .collect(java.util.stream.Collectors.toSet());

        LinkedHashSet<String> uniqueRanking = new LinkedHashSet<>();
        for (String id : rankedItemIds) {
            if (id != null && !id.isBlank()) {
                uniqueRanking.add(id);
            }
        }

        List<String> topK = uniqueRanking.stream()
            .limit(k)
            .toList();

        int hits = (int) topK.stream()
            .filter(relevantIds::contains)
            .count();

        int unjudged = (int) topK.stream()
            .filter(id -> !qrels.containsKey(id))
            .count();

        double precision = hits / (double) k;
        OptionalDouble recall = relevantIds.isEmpty()
            ? OptionalDouble.empty()
            : OptionalDouble.of(hits / (double) relevantIds.size());

        return new RetrievalMetricResult(
            k,
            hits,
            relevantIds.size(),
            uniqueRanking.size(),
            unjudged,
            precision,
            recall
        );
    }
}
```

The function uses qrels that may contain grade 0 and positive grades. `relevanceThreshold` sets the minimum grade treated as relevant. `unjudgedInTopK` helps detect unlabeled results; P@K in this example treats unjudged items as non-hits, so state this assumption explicitly. If a benchmark requires complete qrels, fail validation when top K contains unlabeled items rather than accepting potentially biased metrics.

The snippet deduplicates IDs before slicing top K. If the backend returns the same chunk multiple times, track duplicate rate as a separate metric; never let a repeated ID occupy multiple slots and skew hit counts. If the evaluation target is document-level, map `chunkId` to `sourceId` and collapse the ranking before calling this function.

## 14. Running Evaluation on Spring AI's DocumentRetriever

`DocumentRetriever` returns a ranked list of `Document` objects for a `Query`. You can call the retriever directly to evaluate retrieval without invoking a chat model to generate answers.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(10)
    .similarityThreshold(0.50)
    .build();

for (EvaluationQuery testCase : evaluationQueries) {
    Query query = new Query(testCase.queryText());

    List<Document> retrieved = retriever.retrieve(query);

    List<String> rankedIds = retrieved.stream()
        .map(Document::getId)
        .toList();

    RetrievalMetricResult result = RetrievalMetrics.evaluate(
        rankedIds,
        qrelsByQuery.get(testCase.queryId()),
        5,
        2
    );

    report.add(testCase.queryId(), result);
}
```

`EvaluationQuery`, `qrelsByQuery`, and `report` are application-defined models/helpers. The example configures the retriever to fetch up to 10 results so multiple cutoffs such as 1, 3, 5, and 10 can be calculated from a single ranking. Keep the similarity threshold and `topK` constant within a run so comparisons remain valid.

If you also evaluate a `DocumentPostProcessor` or reranker, save the rankings before and after that step and compute metrics separately. That reveals whether the initial retriever found the evidence and whether the reranker promoted it higher into the top K. Do not collapse every change into a single final number if you want to diagnose root causes.

## 15. Distinguishing Retrieval Metrics from Answer Evaluators

P@K and R@K evaluate document lists against qrels. They do not require LLM-generated answers. Spring AI also provides `Evaluator` and implementations such as `RelevancyEvaluator` or `FactCheckingEvaluator` to assess responses based on the question and context.

| Tool / Metric | Primary Inputs | What Does It Measure? |
|---|---|---|
| Precision@K | Ranked IDs + qrels | Accuracy of the top K |
| Recall@K | Ranked IDs + qrels | Coverage of labeled relevant items |
| RelevancyEvaluator | User query, retrieved context, generated response | Is the response relevant to the query given the context? |
| FactCheckingEvaluator | Claim/response and document context | Is the claim supported by the context? |
| Groundedness evaluation | Response claims and evidence | Are statements backed by evidence? |

A system can achieve high Recall@10 yet still produce wrong answers because the prompt is too long, the model ignores evidence, or synthesis fails. Conversely, an answer may be right on a single query despite low retriever Recall because just one passage happened to suffice. Thus, RAG evaluation needs both retrieval metrics and answer metrics.

In Spring AI 2.1.0, `RelevancyEvaluator` checks whether the response aligns with the user input and context; `FactCheckingEvaluator` verifies claims against documents. These evaluators complement P@K/R@K; they do not compute P@K/R@K on a qrels set themselves. <https://docs.spring.io/spring-ai/reference/2.1.0/evaluation/evaluators.html>

## 16. Designing Retriever Comparison Experiments

To compare BM25, vector search, hybrid retrieval, or embedding models, hold all other conditions constant:

- Use the same query set and qrels version.
- Use the same corpus snapshot, chunking, and ID mappings.
- Use the same permission filters and temporal conditions.
- Use the same cutoff K and metric computation conventions.
- Record the model/index/configuration version of each run.
- Never alter qrels between runs in the same comparison table.

Example report table:

| Run | P@5 | R@5 | P@10 | R@10 | p95 latency |
|---|---:|---:|---:|---:|---:|
| BM25 baseline | 0.72 | 0.48 | 0.58 | 0.77 | 42 ms |
| Vector v1 | 0.68 | 0.61 | 0.54 | 0.84 | 65 ms |
| Hybrid v1 | 0.79 | 0.73 | 0.63 | 0.91 | 88 ms |

The numbers above illustrate presentation format only and are not benchmarks of Spring AI or any specific vector store. In the example, Hybrid achieves higher P@5 and R@5, while latency also increases. Inspect breakdowns by query type and cost to decide whether it fits the product.

### Ablation study

Toggle individual components on/off to understand each contribution:

1. Base retriever.
2. Retriever + query rewrite.
3. Retriever + multi-query expansion.
4. Hybrid retriever.
5. Hybrid + reranker.
6. Hybrid + reranker + filter/dedup.

Keep remaining components fixed while measuring one change. Changing chunk size, embedding model, `topK`, and reranker simultaneously makes it impossible to attribute which component drove the improvement.

## 17. Analyzing Results by Query Group

An average score can mask query groups with vastly different quality. Segment by:

- Query type: exact identifier, semantic question, multi-hop, comparison, multi-intent.
- Language: Vietnamese, English, mixed-language queries.
- Query length: short, medium, long.
- Data type: prose, tables, code, logs, scanned PDFs.
- Difficulty: direct questions, multiple conditions, exceptions, or negations.
- Access permissions: public, tenant-specific, restricted.

If P@5 is high on error-code queries but Recall@10 is low on multi-part queries, you may need decomposition or multi-query. If Recall is high yet P@5 is low, you may need reranking or noise filtering before context augmentation. If only the unaccented Vietnamese group has low metrics, inspect the analyzer, tokenizer, and query normalization.

Never use aggregate metrics to conceal security flaws. A query returning documents outside the tenant is a severe failure even when overall P@K is high. Run dedicated authorization tests and treat any unauthorized result as a release-blocking bug.

## 18. Pitfalls When Interpreting Precision@K and Recall@K

### P@K ignores order within top K

Two rankings with the same set of 5 results in reversed order still yield identical P@5. P@K does not reflect whether a relevant result sits at rank 1 or rank 5. When ordering within top K matters, supplement with MRR, MAP, or nDCG.

### Recall depends on qrels completeness

If experts have only labeled 3 relevant chunks while the corpus holds 5 more undiscovered relevant chunks, Recall@K can appear higher than reality. Expand qrels via pooling and sampling to mitigate this.

### Chunking directly affects the measurement unit

Changing chunk size can turn one old chunk into multiple new chunks. If you reuse old chunk-ID qrels, results no longer share the same unit of comparison. When chunking changes, rebuild mappings and relabel or evaluate at a stable document/source level.

### Duplicates distort metrics

If the same ID appears multiple times, enforce a deduplication policy before slicing top K. Simultaneously monitor duplicate rates so join/retriever bugs are not hidden.

### Similarity scores are not relevance labels

Cosine similarity or distance is a score computed by a model or backend. It does not by itself confirm the document answers the query. Qrels must be labeled independently; never use similarity thresholds to generate ground-truth labels and then evaluate that same retriever with them.

### Threshold and K interact

A high similarity threshold can cause the backend to return fewer than K results. With P@K using a fixed denominator, empty slots lower the score. Report both the actual returned count and threshold configuration to understand why.

## 19. Workflow for Building a Retrieval Benchmark

1. Select a corpus snapshot and define item IDs at the chunk or document level.
2. Collect real queries, strip sensitive data, and assign stable query IDs.
3. Write a relevance rubric with examples for grades 0–3.
4. Pool items from multiple retrievers/versions for expert evaluation.
5. Label independently, adjudicate disagreements, and save the qrels version.
6. Run each retriever with recorded configurations, saving rankings and scores.
7. Compute P@K/R@K at multiple cutoffs while reporting unjudged counts and queries without relevant items.
8. Compute macro averages and break down by query type; add micro averages if needed.
9. Compare baseline and candidate on the exact same query set, qrels, and corpus snapshot.
10. Separately check critical failures such as tenant leaks, stale sources, and missing evidence.
11. Save reports alongside code/configuration versions for reproducibility.

## 20. Checklist Before Publishing Results

- [ ] Query set represents how real users ask questions.
- [ ] Qrels have a clear rubric and defined relevance threshold.
- [ ] Chunk-level or document-level evaluation is chosen consistently.
- [ ] Relevant item counts are recorded for every query.
- [ ] Non-relevant items are distinguished from unjudged items.
- [ ] P@K convention when fewer than K results return is explicitly stated.
- [ ] Duplicate IDs are handled before computing metrics.
- [ ] Queries without relevant items are handled properly for Recall.
- [ ] Macro/micro averaging and cutoff K are documented.
- [ ] Retriever, embedding, chunking, filter, and corpus versions are saved.
- [ ] Results are broken down by query type instead of looking only at averages.
- [ ] Answer quality is evaluated separately from retrieval quality.
- [ ] Tenant isolation and access filters are tested independently.

Precision@K and Recall@K offer two complementary perspectives on retrieval quality across a labeled query set. P@K tells you whether the top K is clean and useful; R@K tells you how much known relevant evidence the list covers. When qrels are carefully built, evaluation units are consistent, and unjudged items are handled transparently, these two metrics let you compare retrievers, tune `topK`, thresholds, hybrid search, and rerankers reproducibly. They should be combined with answer evaluation, citations, latency, cost, and access-control testing to reflect the full quality of a RAG system.

## References

- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 — Evaluators](https://docs.spring.io/spring-ai/reference/2.1.0/evaluation/evaluators.html)
- [Introduction to Information Retrieval — Evaluation in information retrieval](https://nlp.stanford.edu/IR-book/)
- [TREC — Relevance assessments and evaluation](https://trec.nist.gov/)
