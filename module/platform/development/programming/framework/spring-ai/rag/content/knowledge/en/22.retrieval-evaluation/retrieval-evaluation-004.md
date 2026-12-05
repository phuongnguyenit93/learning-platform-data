# Evaluating Ranking with MRR or nDCG When Data Fits

A RAG retriever may return documents on the right topic yet place the critical evidence passage too low in the ranking. When the context only takes the first `topK` documents, ranking directly affects whether the model sees the required evidence. Therefore, evaluating retrieval is not just asking “were relevant documents found?” but also “at which positions do relevant documents appear?”.

Two commonly used ranking metrics are **Mean Reciprocal Rank (MRR)** and **Normalized Discounted Cumulative Gain (nDCG)**. MRR fits when what matters most is that the first relevant result appears early. nDCG fits when there are multiple relevant documents with varying degrees of relevance, and the position of each document matters. Do not pick a metric just because it is popular; base your choice on how users need evidence and how the RAG system consumes the retrieval list.

## 1. From Retrieval Results to a Ranking Evaluation Suite

A retrieval run can return a list of documents ordered by similarity score or fused rank. To evaluate it, you need a standard set of questions and relevance labels for retrievable documents. These labels are commonly called *relevance judgments* or *qrels* (query relevance judgments).

A minimal evaluation suite includes:

| Component | Content | Example |
|---|---|---|
| Query set | Questions representative of users | “Which conditions must be met before deployment?” |
| Corpus/index snapshot | Document set and versions being retrieved | `deployment-guide@v4`, `security-policy@v7` |
| Qrels | Relevance degree of each document per query | Document A has grade 3, document B has grade 1 |
| Run output | Actual ranked list of documents | A, C, B, D |
| Cutoff `k` | Number of top positions evaluated | MRR@5, nDCG@10 |

Qrels must be built independently of the model being evaluated. If a team only labels documents found by a single current retriever, relevant documents missed by that retriever remain unknown; scores can become artificially inflated.

## 2. Choosing the Evaluation Unit: Document or Chunk?

RAG usually retrieves chunks, while users and evaluators may think in terms of documents or sources. Before computing MRR/nDCG, verify whether the ranked unit matches the unit in qrels.

| Unit | When Appropriate | Note |
|---|---|---|
| Source/document | Users need to open the right document or the answer needs only one source | Multiple chunks from the same document may need collapsing into one result |
| Chunk/evidence span | Model needs a specific evidence passage to answer accurately | Qrels must pinpoint the chunk or span supporting the claim |
| Passage/section | Evidence is evaluated at section, page, or long-paragraph level | Requires a rule mapping chunks to stable passages |

For example, if `deployment-guide@v4` has five relevant chunks, document-level evaluation should not count those five chunks as five independent documents. You can deduplicate by `source_id + source_version` before computing metrics. If evaluating at the chunk level, use stable chunk IDs and qrels labeled per chunk.

Do not mix document-level qrels with chunk-level rankings without a conversion rule. A chunk with duplicate content should also not grant multiple favorable slots to a retriever. Deduplication and unit mapping must be fixed before comparing systems.

## 3. Building Relevance Judgments

You can use binary labels or multi-level labels (*graded relevance*).

### Binary labels

- `1`: document/passage contains sufficiently relevant evidence to support the question.
- `0`: irrelevant or does not support the question.

Binary labels are easy to assign and suit questions with one primary source to locate. However, they do not distinguish a passage merely mentioning the topic from a passage directly stating required conditions or procedures.

### Multi-level labels

An example rating scale for RAG:

| Grade | Meaning | Example |
|---:|---|---|
| 3 | Highly relevant: directly contains evidence answering the question | Clearly states readiness conditions required before receiving traffic |
| 2 | Useful: partially supports or provides an important condition | Explains readiness probes without stating full conditions |
| 1 | Weakly relevant: same topic but insufficient to answer | Describes general health checks |
| 0 | Irrelevant or does not support the question | Invoice reconciliation guide |

This scale is an illustrative convention only. The team must write specific labeling instructions and apply the exact same rule across all retrievers. Grade 1 should not merely mean “shares keywords”; it must reflect actual support toward the question.

For questions requiring multiple pieces of evidence, you may need qrels at the evidence-span level or a set of mandatory documents. A single document may support only part of the answer. In that case, beyond nDCG/MRR, add Evidence Recall or coverage to verify whether the system gathered all necessary pieces of evidence.

## 4. Mean Reciprocal Rank (MRR)

MRR measures the position of the first relevant result. For a query (q), Reciprocal Rank (RR) is the inverse of the position of the first relevant document:

\[
RR(q) = \frac{1}{rank_{first}(q)}
\]

If no relevant result appears in the evaluated list, RR is defined as 0 by convention. MRR is the mean RR across the query set:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q} RR(q)
\]

Example:

| Query | Ranking | First Relevant Position | RR |
|---|---|---:|---:|
| Q1 | A(0), B(1), C(1) | 2 | 0.5 |
| Q2 | D(0), E(0), F(1) | 3 | 0.333 |
| Q3 | G(1), H(0), I(1) | 1 | 1.0 |

In the table, numbers in parentheses are binary relevance labels. Then:

\[
MRR = \frac{0.5 + 0.333 + 1.0}{3} \approx 0.611
\]

Closer to 1 is better for MRR. If the first relevant result always appears at position 1, MRR equals 1. If users frequently have to scroll down several positions to spot evidence, MRR drops.

### MRR@k

In RAG, context typically takes only the first `k` results. MRR@k considers only positions 1 through `k`; if no relevant document appears in top-k, RR@k is 0:

\[
RR@k(q) =
\begin{cases}
1/r, & \text{if the first relevant result is at position } r \le k \\
0, & \text{if there is no relevant result in top-}k
\end{cases}
\]

`MRR@5` answers the question: on average, how close to the top does the system place the first relevant result within the five slots the application can inject into context? When reporting, always specify the cutoff; unbounded MRR and MRR@5 are not the same measurement.

### When is MRR appropriate?

MRR is useful when:

- Users typically need only one primary document or evidence passage.
- There is a clear single “answer” result per question.
- The top result has the greatest impact on user experience.
- The team wants to measure whether the system quickly surfaces one sufficient piece of evidence.

MRR does not fully reflect the quality of relevant results at later positions. If a query needs three documents to answer, MRR can still hit 1 even when the remaining two documents are ranked last or missed. It also does not distinguish grade 1 from grade 3 if both are treated as “relevant”.

## 5. Discounted Cumulative Gain (DCG)

DCG evaluates the quality of the entire ranked list while discounting documents at lower positions. With graded relevance, a commonly used gain form is:

\[
gain(rel_i) = 2^{rel_i} - 1
\]

DCG at cutoff (k):

\[
DCG@k = \sum_{i=1}^{k}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

Where:

- `rel_i` is the grade of the document at position `i`.
- `2^rel_i - 1` makes higher-grade documents contribute more heavily.
- `log2(i+1)` discounts contributions of documents at lower positions.

There is a variant using linear gain `rel_i` instead of `2^rel_i - 1`. Pick one formula and keep it consistent when comparing systems. With binary 0/1 grades, gain under the formula above equals 0/1.

DCG is an unnormalized cumulative score. Its value depends on the number of relevant documents and grade distribution in a query, making direct comparisons across different queries inconvenient.

## 6. Normalized Discounted Cumulative Gain (nDCG)

nDCG normalizes DCG by the ideal DCG score (IDCG), which is the best possible ranking achieved by sorting documents in descending order of grade:

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

IDCG is computed by sorting relevant grades in descending order, taking at most `k` grades, and applying the same DCG formula. For queries with fewer than `k` relevant documents, the remaining positions contribute 0.

With non-negative gains and discounts, nDCG@k typically lies in `[0,1]`:

- `1.0`: the list achieves the ideal ranking within the cutoff.
- Near `1.0`: important documents sit near the top of the list.
- Near `0`: important evidence is ranked low or missing.

If a query has no relevant documents, `IDCG@k = 0` and nDCG is undefined. Mark such queries as *unanswerable* or lacking judgment and report them separately. Never silently divide by 0 or assign 1.0. You may establish a convention of assigning 0 in a specific reporting system, but you must publish that convention and avoid mixing them with queries that have evidence.

## 7. Example Calculation of MRR and nDCG

Suppose a query has four documents assigned grades:

| Document | Grade | Meaning |
|---|---:|---|
| A | 3 | Direct evidence |
| B | 2 | Substantial support |
| C | 1 | Weakly relevant |
| D | 0 | Irrelevant |

The ideal ranking is `A, B, C, D`. Consider two retrievers:

| Position | Retriever X | Grade X | Retriever Y | Grade Y |
|---:|---|---:|---|---:|
| 1 | A | 3 | D | 0 |
| 2 | D | 0 | A | 3 |
| 3 | B | 2 | B | 2 |
| 4 | C | 1 | C | 1 |

With MRR, Retriever X has its first relevant result at position 1 so `RR = 1`. Retriever Y has its first relevant result at position 2 so `RR = 0.5`. MRR favors X.

With nDCG@4, using gain (2^{rel}-1):

\[
IDCG@4 = 7 + \frac{3}{\log_2 3} + \frac{1}{\log_2 4}
\approx 9.393
\]

Retriever X:

\[
DCG_X@4 = 7 + 0 + \frac{3}{\log_2 4}
+ \frac{1}{\log_2 5}
\approx 8.931
\]

\[
nDCG_X@4 \approx 8.931/9.393 = 0.951
\]

Retriever Y:

\[
DCG_Y@4 = 0 + \frac{7}{\log_2 3}
+ \frac{3}{\log_2 4}
+ \frac{1}{\log_2 5}
\approx 6.347
\]

\[
nDCG_Y@4 \approx 6.347/9.393 = 0.676
\]

Both metrics rank X higher than Y in this example, but they answer two different perspectives. MRR only cares about the first relevant document; nDCG also considers the relevance levels and positions of B and C. If X puts A first but drops B and C from top-k, MRR can still hit 1 while nDCG drops.

## 8. Choosing MRR or nDCG by Question Type

| Problem Characteristic | MRR | nDCG |
|---|---|---|
| One primary document suffices to answer | Very suitable | Usable but may be more complex than needed |
| Multiple documents jointly support | Fails to measure documents after the first hit | Better suited |
| Varying degrees of relevance | Usually collapsed to relevant/not relevant | Supports graded relevance |
| Topmost positions are critical | Emphasizes position of first relevant result | Gradually discounts by position |
| Sufficient evidence pieces needed for answer | Needs complementary metrics | Can reflect multiple docs, but still add evidence coverage |
| Queries exist with no relevant docs | Can define convention RR = 0 or separate group | IDCG = 0, requires separate handling |

A practical selection approach:

- Use MRR@k when users need to find a primary document or main answer passage as fast as possible.
- Use nDCG@k when multiple results are useful and reliable grades can be assigned.
- Use both when you want to know whether the first result appears early and whether the entire top-k list is well ordered.
- Add Recall@k or Evidence Recall@k when the answer requires gathering multiple evidence passages.

Never use MRR or nDCG as the sole measure of final answer quality. They measure retrieval ranking; they do not confirm the model interpreted evidence correctly, avoided fabricating facts, or cited sources accurately.

## 9. Creating High-Quality Qrels

Qrels are the foundation of metrics. Missing, skewed, or inconsistent labels can steer retriever optimization in the wrong direction.

A labeling workflow can include:

1. Extract representative queries from sanitized logs or from expert-crafted question sets.
2. Define the evaluation unit as document, chunk, or evidence span.
3. Gather candidates from multiple retrievers, manual searches, and authoritative sources.
4. Hide system names and ranks while annotators score relevance to reduce bias.
5. Use a consistent rubric for grades 0, 1, 2, 3.
6. Have at least two people label an important subset; resolve disagreements via adjudication.
7. Save labeling rationales or evidence spans for high grades.
8. Version qrels alongside the query set and corpus snapshot.

When multiple annotators label data, you can measure agreement using weighted Cohen's kappa or Krippendorff's alpha suited for ordinal labels. Low agreement scores typically signal an unclear rubric, ambiguous queries, or insufficient document context; resolve these before using qrels for model selection.

### Avoiding pooling bias

If you only label the top 10 of a current retriever, new systems may discover relevant documents outside the pool unknown to qrels. Those good documents would then be treated as grade 0 or remain unjudged.

To reduce pooling bias:

- Combine top-k outputs from multiple systems using different search methods.
- Add documents found manually by experts and known authoritative sources.
- Label newly surfaced results whenever adding new retrievers.
- Mark unreviewed documents as `unjudged`, and do not assume they are definitely irrelevant during deep analysis.

## 10. Handling Unanswerable and Ambiguous Queries

Not every question has evidence in the corpus. Distinguish:

| Query Status | Meaning | How to Evaluate |
|---|---|---|
| Answerable | At least one supporting document/evidence exists | Compute MRR/nDCG against qrels |
| Unanswerable | Corpus lacks appropriate evidence | Evaluate ability to recognize missing evidence, do not treat nDCG as 1 |
| Unjudged/incomplete | Insufficient info to conclude which documents are relevant | Add judgments; do not treat unlabeled items as definitely irrelevant |
| Ambiguous | Question has multiple plausible interpretations | Split into clearer queries or assign multiple valid evidence groups |

For unanswerable queries, evaluating retrieval ranking can be misleading because there are no relevant documents to rank. Measure separately the rate of returning inappropriate documents, abstention capability, and clarification question quality. If you still include this group in MRR with RR = 0, report the count and percentage of unanswerable queries separately.

## 11. Measuring MRR and nDCG in a RAG Pipeline

Evaluation should run on retriever output before context is truncated, prompts are assembled, or the model generates an answer. Fix:

- Query set and qrels version.
- Corpus/index snapshot, embedding model, and preprocessing version.
- Retriever, filters, query transformation, `topK`, and similarity threshold.
- Deduplication rules and tie-breaking.
- Ranking unit and cutoff `k`.
- Gain function, discount function, and handling of queries without qrels.

If you change query transformation, evaluate both original queries and transformed queries against the same qrels. If you change the reranker, keep the candidate pool fixed when isolating the reranker's impact; afterward, run end-to-end pipeline evaluation.

Report metrics across multiple cutoffs, such as MRR@5, nDCG@5, and nDCG@10, when those values reflect the actual number of documents placed into context. Do not pick a cutoff just because it makes numbers look good; cutoffs must align with token limits, `topK`, and product experience.

## 12. Reference Java Implementation

The code snippet below computes MRR@k and nDCG@k from a ranked list and qrels shaped as `documentId -> relevanceGrade`. The `ranked` list must already be sorted in retrieval order before being passed in.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Map;

record RankedHit(String documentId) {}

final class RankingMetrics {

    private RankingMetrics() {}

    static double mrrAtK(
            List<RankedHit> ranked,
            Map<String, Integer> qrels,
            int k) {
        requirePositiveK(k);

        int limit = Math.min(k, ranked.size());
        for (int i = 0; i < limit; i++) {
            int relevance = relevanceOf(ranked.get(i).documentId(), qrels);
            if (relevance > 0) {
                return 1.0 / (i + 1);
            }
        }
        return 0.0;
    }

    static double ndcgAtK(
            List<RankedHit> ranked,
            Map<String, Integer> qrels,
            int k) {
        requirePositiveK(k);

        double dcg = 0.0;
        int limit = Math.min(k, ranked.size());
        for (int i = 0; i < limit; i++) {
            int relevance = relevanceOf(ranked.get(i).documentId(), qrels);
            dcg += gain(relevance) / log2(i + 2);
        }

        List<Integer> idealGrades = qrels.values().stream()
            .filter(grade -> grade > 0)
            .sorted(Comparator.reverseOrder())
            .limit(k)
            .toList();

        double idcg = 0.0;
        for (int i = 0; i < idealGrades.size(); i++) {
            idcg += gain(idealGrades.get(i)) / log2(i + 2);
        }

        // Query has no relevant documents: nDCG is undefined.
        if (idcg == 0.0) {
            return Double.NaN;
        }
        return dcg / idcg;
    }

    private static double gain(int relevance) {
        return Math.pow(2.0, relevance) - 1.0;
    }

    private static int relevanceOf(
            String documentId,
            Map<String, Integer> qrels) {
        Integer relevance = qrels.get(documentId);
        if (relevance == null) {
            throw new IllegalArgumentException(
                "Missing relevance judgment for document: " + documentId
            );
        }
        if (relevance < 0) {
            throw new IllegalArgumentException("Relevance grade must be non-negative");
        }
        return relevance;
    }

    private static double log2(int value) {
        return Math.log(value) / Math.log(2.0);
    }

    private static void requirePositiveK(int k) {
        if (k < 1) {
            throw new IllegalArgumentException("k must be positive");
        }
    }
}
```

Usage example:

```java
List<RankedHit> ranked = List.of(
    new RankedHit("doc-A"),
    new RankedHit("doc-D"),
    new RankedHit("doc-B"),
    new RankedHit("doc-C")
);

Map<String, Integer> qrels = Map.of(
    "doc-A", 3,
    "doc-B", 2,
    "doc-C", 1,
    "doc-D", 0
);

double mrr = RankingMetrics.mrrAtK(ranked, qrels, 4);
double ndcg = RankingMetrics.ndcgAtK(ranked, qrels, 4);
```

This is a reference implementation for a single query. The qrels map must have an explicit grade for every returned document: grade `0` means evaluated and irrelevant; a missing key means `unjudged`, and the code intentionally throws an error rather than silently treating it as irrelevant. When evaluating an entire dataset, calculate metrics per query and average according to the defined policy. For nDCG, exclude `NaN` queries from the denominator and report the count of queries without relevant qrels separately; never let `NaN` silently turn into 0 or get dropped without reporting.

Before computing metrics, deduplicate results by the evaluation unit. If the same `documentId` appears multiple times, keep its best rank per a fixed rule. Do not allow one document to be counted multiple times simply because it was returned by both vector and keyword retrievers.

## 13. Aggregating Metrics Across Multiple Queries

Dataset-level MRR and nDCG are typically macro averages: each query contributes one value, and then the mean is taken. This prevents long queries or queries with many relevant documents from automatically carrying greater weight.

\[
MeanMetric = \frac{1}{|Q_{evaluated}|}
\sum_{q \in Q_{evaluated}} Metric(q)
\]

For nDCG, `Q_evaluated` must exclude or handle per policy queries where `IDCG=0`. Reports should state:

- Total number of queries in the dataset.
- Number of answerable queries with valid qrels.
- Number of unanswerable queries.
- Number of queries not yet fully judged.
- Number of queries included in the MRR/nDCG denominator.
- Cutoffs, gain function, and empty-query handling.

You can report metrics by query slice such as definitional questions, troubleshooting, error-code questions, multi-source questions, multilingual questions, and follow-up questions. An overall average can mask an important query group that is regressing.

When comparing two retrievers, compute per-query differences on the same test set. You can use paired bootstrap to estimate confidence intervals for the MRR/nDCG difference. If the confidence interval is wide or the difference is small, do not conclude the new system is better from a single run.

## 14. Mistakes When Using MRR and nDCG

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Using MRR for questions requiring multiple pieces of evidence | High score even though many required docs are missed | Use nDCG and Evidence Recall@k |
| Using nDCG with unreliable binary labels | Fails to leverage relevance levels, results hard to interpret | Build a graded relevance rubric or use appropriate binary metrics |
| Labeling every document on the same topic as relevant | Metric rewards topical results without evidence | Score by ability to support the question/claim |
| Building qrels from a single retriever | Pooling bias undervalues other systems | Combine multiple candidate sources and add judgments |
| Changing cutoffs between comparisons | No longer an equivalent comparison | Fix cutoffs per application |
| Skipping chunk/document deduplication | One repeated source occupies multiple slots and skews metrics | Fix evaluation unit and dedup rules before evaluation |
| Treating unjudged as irrelevant | Unfairly penalizes unreviewed documents | Distinguish grade 0 from unjudged |
| Including unanswerable queries in nDCG without handling | IDCG is 0, division undefined | Separate groups and report policy clearly |
| Reporting only a single average score | Masks poorly performing query groups | Report by slice and confidence interval |
| Using MRR/nDCG to conclude answers are correct | Confuses retrieval ranking with generation quality | Evaluate groundedness, correctness, and citations separately |

## 15. Combining with Other Retrieval and Generation Metrics

MRR and nDCG answer questions about ranking. A RAG system needs more perspectives:

| Metric | What Does It Measure? | How Does It Complement MRR/nDCG? |
|---|---|---|
| Recall@k | Are relevant documents/evidence found in top-k? | Measures coverage, not just position |
| Precision@k | How many top-k results are relevant? | Measures noise level in context |
| Evidence Recall@k | Are all required evidence passages present? | Suits questions needing multiple pieces of evidence |
| Hit Rate@k | Is there at least one relevant result in top-k? | Measures ability to find at least one result |
| Faithfulness/Groundedness | Is the answer supported by the context? | Evaluates generation after retrieval |
| Answer correctness | Does the answer match the gold answer? | Measures final outcome for the user |
| Citation precision/coverage | Are citations valid and supporting claims? | Measures source verifiability |

For example, a retriever with high MRR@5 but low Recall@5 may find the first document accurately while missing the remaining evidence. A retriever with strong nDCG where the context builder drops an important document can still produce a wrong answer. Therefore, measure both retriever output and the actual context sent to the model.

## 16. Workflow for Implementing Ranking Evaluation

1. Select question types representative of RAG goals.
2. Define the evaluation unit: document, chunk, or evidence span.
3. Create qrels with binary or graded relevance and a clear rubric.
4. Mark answerable, unanswerable, ambiguous, and unjudged separately.
5. Lock the corpus/index snapshot, query transformation, filters, `topK`, and dedup rules.
6. Run the retriever and save ordered rankings along with scores, sources, and versions.
7. Compute MRR@k when the first relevant result is the focus; compute nDCG@k when multi-result ordering and graded relevance matter.
8. Aggregate macro averages, report valid query counts, and break down by group.
9. Compare systems on the exact same qrels and use paired analysis when needed.
10. Also measure Recall/Evidence Recall, groundedness, answer correctness, and citation quality before concluding on RAG quality.

MRR and nDCG turn the impression “the retriever seems to find the right things” into repeatable measurements. MRR tells you how early the first relevant result appears; nDCG tells you how well the top-k list is ordered across multiple relevance levels. Choosing the right metric, building trustworthy qrels, and holding the evaluation workflow constant help teams improve retrieval based on evidence rather than optimizing a single number blindly.

## References

- [Introduction to Information Retrieval — Evaluation in information retrieval](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-in-information-retrieval-1.html)
- [NIST — Text REtrieval Conference (TREC)](https://trec.nist.gov/)
- [trec_eval — Evaluation software for TREC](https://github.com/usnistgov/trec_eval)
- [BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models](https://arxiv.org/abs/2104.08663)
- [Spring AI Reference — Vector Stores and Search](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
