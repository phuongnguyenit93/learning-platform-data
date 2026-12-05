# Measuring Precision@K, Recall@K, MRR, and nDCG

A vector search system may return results quickly without necessarily placing the right documents at the top of the list. When evaluating retrieval quality in Spring AI, you need a query set with relevance labels and metrics that reflect different aspects of ranking. Four commonly used metrics are **Precision@K, Recall@K, Mean Reciprocal Rank (MRR), and normalized Discounted Cumulative Gain (nDCG)**.

Precision@K tells you how many of the top K results are relevant. Recall@K measures the proportion of known relevant documents retrieved out of all known relevant documents. MRR focuses on the rank of the first relevant result. nDCG evaluates ranking across multiple relevance grades while rewarding relevant documents placed higher in the list.

These metrics complement one another. You should not rely on a single number to conclude whether a retrieval system is good or bad. Results must be computed over a representative query set, with clear relevance labels and versioned corpus and configuration metadata.

## 1. Preparing retrieval evaluation data

Before computing metrics, you need a query set and a list of documents assessed for relevance per query. This label set is commonly called relevance judgments or qrels.

An evaluation record should include:

| Field | Meaning |
|---|---|
| queryId | Stable query identifier |
| queryText | Question or query text |
| expectedContext | User context and relevant business conditions |
| relevantDocumentIds | Documents judged to be relevant |
| relevanceGrade | Relevance grade per document when using graded labels |
| corpusVersion | Version of the searched dataset |
| evaluatorVersion | Version of the labeling guidelines or workflow |

Example query:

~~~json
{
  "queryId": "q-refund-001",
  "queryText": "How long do I have to request a refund?",
  "relevance": {
    "policy-refund-eligibility": 3,
    "policy-refund-process": 2,
    "faq-refund-window": 2,
    "policy-payment": 1
  }
}
~~~

Relevance grades can follow a convention such as:

| Score | Suggested meaning |
|---:|---|
| 3 | Directly answers the question with required conditions or details |
| 2 | Clearly relevant and supports answering, though incomplete |
| 1 | Provides helpful context or indirect relevance |
| 0 | Not relevant or does not help answer |

The rubric must be aligned with the business domain. A document merely mentioning the same topic is not necessarily relevant enough to answer the question. If the question asks for a refund deadline, a document describing payment methods may only be indirectly relevant.

## 2. Building reliable qrels

Metric quality depends directly on label quality. If qrels omit relevant documents or are labeled inconsistently, metrics may reflect errors in the labels rather than retrieval errors.

A labeling workflow should include:

1. Collecting real-world queries or queries constructed from representative business needs.
2. Identifying which documents in the corpus can answer or support each query.
3. Building a candidate pool using multiple methods, such as lexical search, vector search, and current retrieval.
4. Having domain-knowledgeable annotators evaluate candidates using a standardized rubric.
5. Recording missed relevant documents and annotator disagreements.
6. Reviewing queries with insufficient labels or multiple valid interpretations.

Do not label only the documents returned by the current system. If you only judge current outputs, qrels will miss documents that a better system would find. Build candidate pools from multiple methods and add judgments whenever new relevant documents are discovered.

An unjudged document is not necessarily irrelevant. In some qrels benchmarks, unlabeled documents are treated as non-relevant when computing metrics; this can reduce reliability if the candidate pool is incomplete. Document the policy used for unjudged documents.

## 3. Precision@K

Precision@K measures the proportion of relevant results within the top K positions of the retrieval list:

\[
P@K = \frac{\text{number of relevant documents in top K}}{K}
\]

With binary evaluation, a document is considered relevant when its relevance grade exceeds 0 or meets the chosen business threshold.

For example, the system returns 5 documents and 3 are relevant:

\[
P@5 = \frac{3}{5} = 0.6
\]

Precision@5 of 0.6 means 60% of the slots in the top 5 contain documents judged relevant by qrels.

### 3.1. When is Precision@K useful?

Precision@K fits when the application needs to minimize noisy results in a short list read by users or an LLM:

- Displaying only the top three to five documents.
- Limiting how many chunks enter the context window.
- High per-document processing cost.
- Irrelevant results could mislead the generated answer.

High precision indicates low noise at the top of the list. However, high precision does not mean the system found every relevant document. A query with 20 relevant documents where the system returns only two valid ones in the top 2 still achieves P@2 of 1.0.

### 3.2. When fewer than K results are returned

The standard convention for Precision@K uses K as the denominator, even if the system returns fewer than K documents. For example, requesting top 5 but receiving only two results, both relevant, yields P@5 = 2/5 = 0.4. Some tools or reports use the actual returned count as the denominator; if you choose that approach, state it explicitly because values are no longer directly comparable with the standard convention.

In retrieval evaluations, configure backends to return K results when possible and apply a single convention consistently across all runs.

## 4. Recall@K

Recall@K measures the fraction of known relevant documents found within the top K positions out of all known relevant documents:

\[
R@K = \frac{\text{number of relevant documents in top K}}{\text{total number of relevant documents in qrels}}
\]

For example, qrels contain four relevant documents and top 5 finds three of them:

\[
R@5 = \frac{3}{4} = 0.75
\]

Recall@5 of 0.75 means the system found 75% of the labeled relevant documents.

### 4.1. When is Recall@K useful?

Recall@K matters when missing a document could leave the answer incomplete:

- Questions requiring synthesis across multiple rules or sources.
- Business workflows with conditions spread across different documents.
- Systems needing complete evidence before synthesizing.
- Retrieval acting as candidate generation for a reranker or downstream stage.

Low recall means critical documents never reach the reranker or LLM, even if downstream stages work well.

### 4.2. Recall depends on qrels completeness

The denominator of Recall@K is the number of known relevant documents. If qrels omit relevant documents, computed recall can be skewed upward or downward. For queries with many eligible documents, invest in discovering and labeling enough candidates.

If a query has zero relevant documents in qrels, Recall is undefined because the denominator is 0. Exclude such queries from the average Recall calculation and report the excluded count, or handle them under a separate no-answer query group with its own rules.

## 5. Mean Reciprocal Rank (MRR)

MRR measures the position of the first relevant result. The Reciprocal Rank (RR) of a query is the inverse rank of the first relevant document:

\[
RR(q) = \frac{1}{rank_{\text{first relevant}}}
\]

If no relevant result appears in the evaluated list, RR is 0. MRR is the mean RR over the query set:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q} RR(q)
\]

Example:

| Query | Rank of first relevant document | RR |
|---|---:|---:|
| Q1 | 1 | 1.00 |
| Q2 | 2 | 0.50 |
| Q3 | 4 | 0.25 |
| Q4 | Not found | 0.00 |

\[
MRR = \frac{1 + 0.5 + 0.25 + 0}{4} = 0.4375
\]

Higher MRR indicates users encounter a relevant result earlier in the list on average.

### 5.1. When is MRR useful?

MRR fits scenarios where users only need to find one good result first:

- Q&A where a single primary document answers the question.
- Locating the best-matching guide or policy page.
- Search UI prioritizing the top result for the user to open.
- Systems measuring how well they place the first answer near the top.

MRR does not measure how many relevant documents appear after the first one. A list with one good document at rank 1 and many relevant ones missed or buried at the bottom can still have high MRR despite low recall. Therefore, do not use MRR as a replacement for Recall@K or nDCG.

### 5.2. MRR with a cutoff

When taking only the top K, you can compute reciprocal rank over the top K list: a first relevant document beyond K counts as not found and gives RR = 0. State the cutoff explicitly, such as MRR@10, when the evaluated list is truncated.

For queries that inherently have no answering document, decide whether to include them in MRR. If the goal is to measure answer retrieval for answerable queries, exclude the no-answer group from the MRR denominator and report false-positive/no-result rates separately. If no-answer queries are included, publish the exact calculation rule.

## 6. normalized Discounted Cumulative Gain (nDCG)

nDCG evaluates ranking when documents have multiple relevance grades. This metric rewards placing high-relevance documents near the top and discounts documents appearing deeper in the list.

First, compute Discounted Cumulative Gain (DCG):

\[
DCG@K = \sum_{i=1}^{K}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

Where:

- \(rel_i\) is the relevance grade of the document at position i.
- \(2^{rel_i}-1\) is the gain, representing the document's utility.
- \(\log_2(i+1)\) is the discount, reducing the contribution of lower-ranked documents.

Next, sort the documents in descending order of relevance grade to compute Ideal DCG (IDCG), the maximum DCG achievable with that set of relevant documents:

\[
nDCG@K = \frac{DCG@K}{IDCG@K}
\]

If IDCG is 0 because no relevant documents are labeled, nDCG is undefined for that query. Exclude it from the average or apply an explicit evaluation policy.

With the gain formula above, nDCG falls between 0 and 1 when evaluated over the same qrels and labeling policy. Values closer to 1 indicate rankings closer to the ideal order.

## 7. Example computing all four metrics

Suppose a query has four relevant documents in qrels:

| Document | Relevance grade |
|---|---:|
| doc-A | 3 |
| doc-C | 2 |
| doc-D | 1 |
| doc-F | 1 |

The system returns the top 4:

| Rank | Document | Relevance grade |
|---:|---|---:|
| 1 | doc-A | 3 |
| 2 | doc-X | 0 |
| 3 | doc-C | 2 |
| 4 | doc-D | 1 |

With a relevance threshold greater than 0:

\[
P@4 = \frac{3}{4} = 0.75
\]

Out of four relevant documents, the system retrieved three:

\[
R@4 = \frac{3}{4} = 0.75
\]

The first relevant document is at rank 1:

\[
RR = \frac{1}{1} = 1
\]

DCG@4:

\[
DCG@4 = (2^3-1) + \frac{0}{\log_2 3}
 + \frac{2^2-1}{\log_2 4}
 + \frac{2^1-1}{\log_2 5}
\]

\[
DCG@4 \approx 7 + 0 + 1.5 + 0.4307 = 8.9307
\]

The ideal ordering is doc-A, doc-C, doc-D, doc-F with grades 3, 2, 1, 1:

\[
IDCG@4 = (2^3-1) + \frac{2^2-1}{\log_2 3}
 + \frac{1}{\log_2 4}
 + \frac{1}{\log_2 5}
\]

\[
IDCG@4 \approx 7 + 1.8928 + 0.5 + 0.4307 = 9.8235
\]

Therefore:

\[
nDCG@4 \approx \frac{8.9307}{9.8235} \approx 0.909
\]

Summary of illustrative results:

| Metric | Value | Interpretation |
|---|---:|---|
| Precision@4 | 0.75 | Three of the top four slots are relevant |
| Recall@4 | 0.75 | Retrieved three of four relevant documents |
| RR | 1.00 | First relevant document is at rank 1 |
| nDCG@4 | 0.909 | Ranking is close to ideal, with one noisy slot |

This example shows MRR reaching 1.0 while nDCG stays below 1 because the remaining relevant documents are not ordered optimally. The first-position metric alone does not reflect the quality of the entire list.

## 8. Comparing the meaning of the four metrics

| Metric | Question answered | Focuses on | Main limitation |
|---|---|---|---|
| Precision@K | How many of the top K results are right? | Cleanliness of the top list | Ignores relevant documents missed beyond top K |
| Recall@K | How many of all relevant documents were found? | Coverage | Depends on complete qrels |
| MRR | Where does the first relevant result appear? | First useful result | Ignores relevant results appearing later |
| nDCG@K | How well are documents of varying relevance ordered? | Full-list ranking quality | Requires a reliable graded relevance rubric |

Choose primary metrics based on product goals:

- If the context window is small and noise must stay low, track Precision@K.
- If gathering sufficient evidence across multiple documents matters, track Recall@K.
- If users need one good result right away, track MRR.
- If relevance varies by degree and rank order matters, track nDCG@K.

A retrieval dashboard should display multiple metrics side by side instead of collapsing them into a single score. If you must select one primary optimization target, base it on business risk and keep the remaining metrics as guardrails.

## 9. Choosing K and the relevance threshold

K is the number of top positions evaluated. K should reflect how many documents the system actually consumes:

- Search UIs may care about P@3 or MRR@5.
- RAG may require Recall@10 or nDCG@10 before passing context to generation.
- Candidate generation for a reranker may require Recall@50 or Recall@100.

Do not report only one K. Measure across multiple cutoffs such as 1, 3, 5, 10, and 20 to observe how quality shifts with depth. When comparing two configurations, use the same cutoffs and the same query set.

For binary Precision and Recall, specify the grade threshold treated as relevant. For example:

- grade greater than 0: every helpful document counts.
- grade 2 or higher: only clearly relevant documents count.
- grade equal to 3: only directly answering documents count.

Changing the threshold changes P@K and Recall@K. Store the threshold in evaluation configuration and never alter it between benchmark runs without documenting it.

## 10. Macro-average and aggregating across queries

Typically, metrics are computed per query and then averaged:

\[
MacroMetric = \frac{1}{|Q|}\sum_{q \in Q} Metric(q)
\]

Macro-averaging gives each query equal weight. This fits when measuring experience quality across diverse questions, regardless of whether a query has few or many relevant documents.

For Precision and Recall, micro-averaging can be computed by summing hits and denominators across all queries before dividing. Micro-averaging gives heavier weight to queries with more relevant documents or more evaluated slots. The two methods answer different questions; reports must state whether macro or micro is used.

MRR and nDCG are normally averaged per query. Do not sum RR or nDCG across documents and divide by document count.

Also report:

- Number of evaluated queries.
- Number of queries excluded due to missing valid qrels.
- Number of queries returning zero relevant documents.
- Metric distribution across question groups.
- Confidence intervals or variance when the query set is large enough.

## 11. Handling documents, chunks, and duplicate IDs

In RAG, `VectorStore` usually returns chunks, whereas qrels are sometimes labeled at the document level. These two levels cannot be interchanged arbitrarily.

Suppose a document has 10 chunks. If the top 5 contains five chunks from that same document, chunk-level metrics may count five hits even though the user receives only one unique source. Decide which granularity to evaluate:

- **Chunk-level:** each chunk is an independent result; suitable when the LLM consumes chunks directly.
- **Document-level:** group chunks by `sourceId`/`documentId` and count each document once; suitable when the UI or business cares about sources.
- **Passage-level:** evaluate concrete evidence passages, which may differ from current chunk boundaries.

If the goal is to measure source documents, deduplicate by `documentId` before computing metrics. If the goal is to measure chunk context quality, keep chunks separate and label at the chunk or passage level.

Do not allow near-identical chunks from a single source to occupy the entire topK unnoticed. You can also track unique source ratio in topK or diversity, though not as a substitute for Precision/Recall.

## 12. Evaluating retrieval in Spring AI

Spring AI provides the `VectorStore` abstraction for running similarity search. Use `SearchRequest` to fix query, `topK`, filter expressions, and backend-supported search parameters:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class RetrievalRunner {

    private final VectorStore vectorStore;

    public RetrievalRunner(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(10)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

An external evaluator takes `queryId`, the ranked list of `Document`s, and the corresponding qrels, then computes the metrics. Keep retrieval and metric calculation decoupled so you can compare multiple `VectorStore` implementations or configurations without changing the scoring logic.

If a query requires a metadata filter, supply that exact filter in `SearchRequest` and persist that condition in the evaluation dataset. Never evaluate a tenant-A-scoped query using unfiltered results or another tenant's filter.

## 13. Java example computing Precision@K, Recall@K, MRR, and nDCG

The following code illustrates a backend-independent evaluator. `rankedIds` must reflect the exact ranking order after applying the chosen deduplication policy. The `relevanceById` map holds the grade for each judged document:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import java.util.Set;

public final class RetrievalMetrics {

    private RetrievalMetrics() {
    }

    private static List<String> uniqueRanking(List<String> rankedIds) {
        return new ArrayList<>(new LinkedHashSet<>(rankedIds));
    }

    public static double precisionAtK(
            List<String> rankedIds,
            Set<String> relevantIds,
            int k) {

        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }

        List<String> ranking = uniqueRanking(rankedIds);
        long hits = ranking.stream()
            .limit(k)
            .filter(relevantIds::contains)
            .count();

        // Standard P@K uses K as the denominator, even if fewer than K
        // unique results were returned.
        return (double) hits / k;
    }

    public static OptionalDouble recallAtK(
            List<String> rankedIds,
            Set<String> relevantIds,
            int k) {

        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }
        if (relevantIds.isEmpty()) {
            return OptionalDouble.empty();
        }

        List<String> ranking = uniqueRanking(rankedIds);
        long hits = ranking.stream()
            .limit(k)
            .filter(relevantIds::contains)
            .count();

        return OptionalDouble.of(
            (double) hits / relevantIds.size()
        );
    }

    public static double reciprocalRank(
            List<String> rankedIds,
            Set<String> relevantIds) {

        List<String> ranking = uniqueRanking(rankedIds);
        for (int i = 0; i < ranking.size(); i++) {
            if (relevantIds.contains(ranking.get(i))) {
                return 1.0 / (i + 1);
            }
        }
        return 0.0;
    }

    public static OptionalDouble ndcgAtK(
            List<String> rankedIds,
            Map<String, Integer> relevanceById,
            int k) {

        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }

        List<String> ranking = uniqueRanking(rankedIds);
        double dcg = 0.0;
        for (int i = 0; i < Math.min(k, ranking.size()); i++) {
            int grade = relevanceById.getOrDefault(ranking.get(i), 0);
            dcg += gain(grade) / log2(i + 2.0);
        }

        List<Integer> idealGrades = relevanceById.values().stream()
            .filter(grade -> grade > 0)
            .sorted(Comparator.reverseOrder())
            .limit(k)
            .toList();

        double idcg = 0.0;
        for (int i = 0; i < idealGrades.size(); i++) {
            idcg += gain(idealGrades.get(i)) / log2(i + 2.0);
        }

        if (idcg == 0.0) {
            return OptionalDouble.empty();
        }
        return OptionalDouble.of(dcg / idcg);
    }

    private static double gain(int relevanceGrade) {
        return Math.pow(2.0, relevanceGrade) - 1.0;
    }

    private static double log2(double value) {
        return Math.log(value) / Math.log(2.0);
    }
}
~~~

This evaluator uses grades greater than 0 as relevant for binary Precision/Recall and integer grades for nDCG. Validate qrels data before computing: grades must be non-negative, IDs non-empty, each document must have one consistent label per query, and result lists must be deduplicated at the appropriate granularity.

In this example, documents absent from the relevance map receive grade 0. That is valid only when qrels have judged enough candidates or the benchmark policy treats unjudged documents as non-relevant. If the candidate pool is incomplete, add judgments instead of assuming every unlabeled document is wrong.

## 14. Averaging metrics across a query set

After computing metrics per query, average the valid values:

~~~java
import java.util.List;
import java.util.OptionalDouble;

public final class MetricAggregation {

    private MetricAggregation() {
    }

    public static OptionalDouble macroAverage(
            List<Double> queryScores) {

        if (queryScores.isEmpty()) {
            return OptionalDouble.empty();
        }

        double sum = queryScores.stream()
            .mapToDouble(Double::doubleValue)
            .sum();

        return OptionalDouble.of(sum / queryScores.size());
    }
}
~~~

In production systems, store per-query metrics alongside `queryId` and benchmark configuration. When a query has no relevant qrels, Recall and nDCG may be undefined; never feed `NaN` values into averages. Record the number of skipped queries and the reasons.

Do not store only averages. Per-query distributions expose low-performing question groups masked by easier ones. You can report medians, percentiles, or the percentage of queries meeting a target threshold alongside the macro-average.

## 15. Evaluating before and after reranking

If the pipeline includes a reranker, measure quality at two points:

1. Candidate retrieval from `VectorStore`.
2. The list after reranking and before entering the context.

Candidate retrieval needs high enough Recall@K so required documents are not omitted. A reranker can improve Precision@K and nDCG@K by lifting fitting documents to the top, but it cannot rank a document that candidate retrieval never found.

Example:

| Stage | Recall@20 | nDCG@5 | Role |
|---|---:|---:|---|
| Vector retrieval | 0.92 | 0.68 | Gather broad enough candidates |
| After reranking | 0.90 | 0.84 | Improve top-rank ordering |

Recall may drop slightly if the downstream step truncates the list from 20 down to 5. What matters is whether essential documents remain in the final context and whether top-rank ordering improves toward the goal. Do not compare two stages across different cutoffs or qrels sets without explicitly noting it.

## 16. Evaluating by query group

Overall averages can hide weaknesses by language, document type, or question style. Segment by:

- Short queries vs. long queries.
- Diacritic Vietnamese, unaccented Vietnamese, or multilingual queries.
- Definition, procedural, numeric, or conditional questions.
- Queries with proper nouns, product codes, or domain terminology.
- Single-document queries vs. multi-document synthesis queries.
- Queries with metadata filters vs. unfiltered queries.
- Different tenants, access scopes, or collections.

Example breakdown table:

| Query group | Precision@5 | Recall@10 | MRR | nDCG@10 |
|---|---:|---:|---:|---:|
| Definitions | 0.88 | 0.91 | 0.92 | 0.90 |
| Procedures | 0.76 | 0.84 | 0.81 | 0.79 |
| Numbers/deadlines | 0.69 | 0.72 | 0.74 | 0.70 |
| Domain terminology | 0.71 | 0.80 | 0.77 | 0.75 |

These values illustrate reporting format only. When a query group has few samples, metrics fluctuate widely; report the query count in each group and avoid drawing conclusions from just a few examples.

## 17. Comparing retrieval configurations fairly

When changing embedding model, chunk size, overlap, distance metric, filter, or `topK`, hold other factors constant so you know which change made the difference.

A benchmark can record:

| Component | Information to fix or version |
|---|---|
| Corpus | Snapshot or `corpusVersion` |
| Parser | Name and `parserVersion` |
| Chunking | Size, overlap, and `chunkerVersion` |
| Embedding | Provider, model, version, dimensions |
| VectorStore | Backend, index name, metric, and index algorithm |
| SearchRequest | `topK`, threshold, filter, and search parameters |
| Reranker | Model and configuration, if present |
| Qrels | Label version and rubric |
| Evaluator | Formulas, cutoffs, and unjudged policy |

Run the exact same query set across configurations using the same qrels. If the corpus or qrels change, treat it as a new benchmark or re-evaluate all previous configurations on the new snapshot.

## 18. Common mistakes when interpreting metrics

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Reporting only Precision@K | Misses omitted relevant documents | Also report Recall@K |
| Reporting only MRR | Measures only the first relevant result | Supplement with nDCG or Recall |
| Using nDCG without a graded rubric | Relevance scores lack consistency | Standardize labeling guidelines |
| Qrels only contain current system outputs | Biased candidate pool | Pool candidates from multiple methods |
| Not fixing cutoff K | Results cannot be compared directly | Specify K for every metric |
| Not stating behavior when fewer than K returned | Precision may follow different conventions | Publish the denominator used |
| Mixing chunk and document IDs | A single source can be counted multiple times | Choose granularity and deduplicate consistently |
| Assuming unjudged documents are definitely irrelevant | Incomplete qrels distort metrics | Expand pool and document unjudged policy |
| Collapsing all queries into one score | Weak query groups get masked | Report metrics per group |
| Comparing across different corpora | Data changes alter qrels | Freeze the corpus snapshot |
| Treating empty results as retrieval failure | No matching document may exist | Separate no-result cases from technical errors |

## 19. Retrieval quality evaluation workflow

~~~mermaid
flowchart TD
    A["Define retrieval goals"] --> B["Build representative query set"]
    B --> C["Pool candidates from multiple methods"]
    C --> D["Assign relevance grades and review qrels"]
    D --> E["Freeze corpus and configuration"]
    E --> F["Run VectorStore similarity search"]
    F --> G["Record ranked ID list"]
    G --> H["Compute Precision@K, Recall@K, MRR, nDCG"]
    H --> I["Analyze by query group"]
    I --> J["Compare baseline and candidate config"]
    J --> K{"Meets targets and guardrails?"}
    K -->|Yes| L["Save benchmark and configuration"]
    K -->|No| M["Tune embedding, chunking, filter, or reranking"]
    M --> E
~~~

Execution steps:

1. Choose product goals and primary metrics.
2. Create a query set representative of users, languages, and business domains.
3. Build qrels with binary or graded labels.
4. Freeze corpus, model, chunker, index, and `SearchRequest`.
5. Run retrieval and store ranked document IDs.
6. Compute metrics at multiple cutoffs.
7. Analyze results overall and by group.
8. Tune one component at a time, then rerun the same benchmark.
9. Archive results, configuration versions, and deployment decisions.

## 20. Application principles

When measuring Precision@K, Recall@K, MRR, and nDCG, keep these principles in mind:

1. Have a reliable query set and qrels before computing metrics.
2. Precision@K measures top-list accuracy; Recall@K measures coverage of relevant documents.
3. MRR focuses on the first relevant result.
4. nDCG evaluates the full ranking across graded relevance levels.
5. State cutoff K, relevance threshold, and unjudged document policy explicitly.
6. Choose consistent chunk/document granularity and handle duplicates appropriately.
7. Compute metrics per query before aggregating; specify macro or micro averaging.
8. Evaluate candidate retrieval and reranking separately in multi-stage pipelines.
9. Break down metrics by query group to uncover weaknesses hidden by averages.
10. Hold corpus, embedding model, chunker, index, and qrels constant when comparing configurations.

Spring AI provides `VectorStore` and `SearchRequest` to retrieve ranked `Document` lists. Qrels and evaluators add an external measurement layer that turns retrieval outputs into metrics comparable over time. Used together with clear objectives and read side by side—Precision@K, Recall@K, MRR, and nDCG—they let development teams diagnose whether the system lacks precision, misses evidence, or ranks poorly, and pick the right improvements.
