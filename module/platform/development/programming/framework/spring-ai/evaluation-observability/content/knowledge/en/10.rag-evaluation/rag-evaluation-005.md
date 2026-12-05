# Designing Precision, Recall, and Ranking Metrics When Appropriate Labels Exist

> **Chapter:** RAG Evaluation  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI applications with test datasets, relevance/fact-checking criteria, and RAG or tool-calling tests; combining metrics, traces, tokens, latency, and cost to detect quality regressions when changing prompts, models, or pipelines.

## Learning Objectives

After this lesson, you will be able to:

1. Identify **what type of labels you possess** and choose retrieval metrics that can genuinely be computed from those labels.
2. Fully define `Precision@K`, `Recall@K`, `Hit@K`, `MRR@K`, `AP/MAP@K`, and `nDCG@K`, including conventions when no relevant documents exist or labels are incomplete.
3. Design **qrels** (query relevance judgments), query sets, labeling workflows, aggregation methods, and change-acceptance criteria reproducibly.
4. Implement an input-validated scorer in Java and apply it to document lists retrieved from Spring AI.
5. Explain why high retrieval scores can still lead to poor answers, and how to link measurements with traces/metrics for each pipeline version.

## 1. Start from Labels, Not from Formulas

In Retrieval-Augmented Generation (RAG), the retriever ranks document segments likely to answer a question. To measure whether the system retrieves sources well, you must first know **which results count as right**.

Two questions must be kept distinct:

- **Relevance:** Out of the returned results, how many contain appropriate evidence, and where are the strong pieces of evidence positioned?
- **Coverage:** Out of the documents, passages, or facts needed to answer, how many did the system find?

A result list can lead with a correct document while missing three other sources. In that case, `Hit@K` or `MRR` can be very high even while `Recall@K` is low. Conversely, the retriever may find all sources yet rank them near the bottom, causing them to be truncated from the context.

```mermaid
flowchart TD
    Q["Versioned question set"] --> L["Relevance labels (qrels)"]
    Q --> R["Run retriever"]
    R --> O["Ordered ID list"]
    L --> D{"What label type?"}
    D -->|Binary and exhaustive| M["Precision, Recall, Hit, MRR, MAP"]
    D -->|Graded relevance| N["nDCG, ranking metrics"]
    D -->|Partial / unjudged| P["Expand labels, report judgment coverage"]
    O --> M
    O --> N
    O --> P
    M --> E["Compare by query and group"]
    N --> E
    P --> E
    E --> V["Regression + trace/latency/cost"]
```

### Why Must Appropriate Labels Exist?

Some telemetry can be measured **without labels**, such as result counts, retrieval latency, or token counts. However, those are **not precision/recall metrics**. Without a verified list of right documents or a validated labeling rubric, you cannot claim “retrieval precision = 90%” from cosine similarity scores or from a model grading itself.

In this lesson, `qrels` denotes the mapping **(question, document/chunk) → relevance label**. The same document can be relevant for question A and irrelevant for question B.

## 2. Choosing Metrics Using a Condition Matrix

| Data / Need | Appropriate Metric | Required Condition | Do Not Infer |
| --- | --- | --- | --- |
| Have **binary labels** and know the full relevant set | `Precision@K` and `Recall@K` | Same ID granularity; top-K results are labeled | Precision alone represents coverage |
| Only need to find **one source sufficient to answer** | `Hit@K`, `MRR@K` | Relevant sources identified; ranking is reliable | One hit means a multi-source question is satisfied |
| Question requires **multiple sources** | `Recall@K`; plus fact-level coverage | Reliable gold set, or support-set structure | High MRR means all evidence was found |
| Need to evaluate **both multiple hits and rank order** | `AP@K`, `MAP@K` | Binary labels, rank order, and total relevant count are clear | MAP replaces evaluating answer content |
| Have **graded labels** (e.g., 0–3) | `nDCG@K` | Consistent graded rubric, sufficient labels across ranked list | Vector similarity score equals graded relevance |
| Only **part of results** are labeled | Report `judgment coverage`, expand qrels; optionally report bounded/assumption-dependent metrics | Explicitly state unjudged items and scope of conclusions | Default unjudged documents to wrong |
| Question **has no answer in the corpus** | Missing-evidence detection rate, proper abstention behavior | `answerable=false` label, fixed corpus and access scope | Arbitrarily assign `Recall@K = 1` when denominator is 0 |
| Only have **prompt/context and answer** | Answer relevance, groundedness, fact checking | Answer rubric and reference sources | That this directly measures retrieval recall |

A system can report multiple metrics, but each metric must answer a specific question. For policy knowledge bases, **Recall@K** is often critical because missing an exception produces a wrong answer. For single-clause lookup tools, **MRR@K** is helpful because the first hit's position governs usability. For rerankers, **nDCG@K** fits well when documents provide varying degrees of support.

## 3. Designing Qrels: Which Labels, at Which Level?

### 3.1. Defining Relevance by Answer-Bearing Ability

Suppose a hypothetical question is:

> “How far in advance must an employee submit a travel request, who approves it, and when is additional approval required?”

The document set contains:

| ID | Content | Binary Label | Graded Relevance |
| --- | --- | ---: | ---: |
| `D10` | Deadline is **at least 3 business days** | 1 | 3 |
| `D11` | **Department head** is the approver | 1 | 2 |
| `D12` | **Exceeding the cap** requires additional finance approval | 1 | 1 |
| `D17` | Meal allowance rates; does not answer the three points above | 0 | 0 |
| `D18` | Hotel booking instructions; does not answer the three points above | 0 | 0 |

In this example, `D10`, `D11`, and `D12` all receive **binary label 1** because each contains a mandatory point. The graded 3, 2, 1 scale is an **illustrative convention for priority/contribution** in this specific scenario; it does not mean the additional-approval condition is less important in every business domain. If risk is high, an expert could assign `D12` grade 3.

When using graded labels, document the rubric explicitly, for example:

| Grade | Example Meaning |
| ---: | --- |
| 0 | Does not help answer, or wrong version/unauthorized |
| 1 | Contains supporting evidence, but does not resolve a whole sub-question by itself |
| 2 | Directly supports a mandatory point |
| 3 | Exact evidence with full conditions, especially critical to the query |

Do not derive levels 0–3 **from similarity scores**. Labels should be reviewed by domain experts or produced through a controlled annotation workflow; if using LLM-as-a-judge, check agreement with a human-labeled sample and record the judge version.

### 3.2. Document Level or Chunk Level?

A source document may be split into multiple chunks:

```text
source_document_id = POLICY-12
  chunk_id = POLICY-12#1: "Submission deadline is 3 days ..."
  chunk_id = POLICY-12#2: "Exception: urgent cases ..."
  chunk_id = POLICY-12#3: "Approver is the department head ..."
```

If the gold set contains `POLICY-12` while the retriever returns three `chunk_id`s, you must decide:

1. **Chunk-level:** qrels contain `POLICY-12#1`, `#2`, `#3` with individual labels; measures ability to locate the exact passage.
2. **Document-level:** map chunks back to `source_document_id`, then compute source-document metrics under an explicit deduplication rule.
3. **Fact-level:** specify which facts require which support sets, then score coverage of facts that have complete evidence in context.

When measuring at the source-document level, one source appearing in three slots must not be counted as three **distinct documents**. However, preserve the raw ranking to observe wasted slots/tokens caused by near-duplicate chunks.

### 3.3. Versioned Qrels

Labels can be stored in JSON Lines or an equivalent table:

```json
{
  "case_id": "travel-approval-001",
  "question": "How far ahead to submit travel, who approves, when is extra approval needed?",
  "answerable": true,
  "corpus_version": "travel-policy-v3",
  "label_version": "qrels-v2",
  "label_unit": "source_document_id",
  "binary_relevant_ids": ["D10", "D11", "D12"],
  "grades": {
    "D10": 3,
    "D11": 2,
    "D12": 1,
    "D17": 0,
    "D18": 0
  },
  "judgments_exhaustive": true,
  "tags": ["multi-fact", "policy", "conditional"]
}
```

**Note:** `judgments_exhaustive = true` is valid only if the dataset author knows the complete set of relevant sources in the evaluation corpus. In large repositories, asserting “no other relevant documents exist” is hard to guarantee; in that case, mark labels as incomplete and qualify the measurements.

A well-formed qrels version also records user context, language, effective date, authorized sources, reviewer, rubric, and update date. Avoid mixing evaluation scores across a `corpus_version` different from the one used to build the labels.

## 4. Metric Definitions and Common Pitfalls

For a given question, let:

- `R`: set of relevant IDs under **exhaustive binary labels**, with `|R| > 0`.
- `L = [d1, d2, ..., dn]`: ordered ranking returned by the retriever.
- `K`: number of top slots to measure, `K >= 1`.
- `rel(i) = 1` if the ID at position `i` is relevant and has not already been counted at an earlier position (for duplicates); otherwise `0`.

We have `hits(K) = Σ rel(i)` for `i` from 1 to `min(K, n)`.

### 4.1. Precision@K: Cleanliness of the Top K

\[
\operatorname{Precision@K}=\frac{hits(K)}{K}
\]

If `K=5` and the retriever returns two relevant documents and three noisy ones, `Precision@5 = 2/5 = 0.4`. This lesson uses a **fixed denominator K** even when the system returns fewer than K results: empty slots count as non-hits. Some systems use the returned count as denominator; never mix both conventions across comparison runs.

High precision helps when model context is token-constrained, but it **does not directly measure how many required sources were missed**.

### 4.2. Recall@K: Completeness of Labeled Sources

\[
\operatorname{Recall@K}=\frac{hits(K)}{|R|}
\]

If the gold set has four required sources and the top 5 finds only three, `Recall@5 = 3/4 = 0.75`. This metric depends heavily on **qrels completeness**. Label sets missing relevant documents inflate or deflate recall depending on how unjudged hits are handled.

**If `R` is empty:** the standard formula has denominator 0, so return *not applicable* and evaluate unanswerable cases separately; never inject 0 or 1 into average recall.

### 4.3. Hit@K and MRR@K: The First Evidence

\[
\operatorname{Hit@K} =
\begin{cases}
1 & \text{if } hits(K)>0\\
0 & \text{if } hits(K)=0
\end{cases}
\]

For answerable queries, reciprocal rank is:

\[
\operatorname{RR@K} =
\begin{cases}
1/r & \text{if the first hit has rank } r \le K\\
0 & \text{if there is no hit in the top K}
\end{cases}
\]

`MRR@K` is the mean of `RR@K` across multiple queries. When only a single piece of evidence is needed, MRR shows whether the retriever surfaces the answer near the top. For questions needing three documents, MRR can still equal 1 as soon as the first document is found.

### 4.4. AP/MAP@K: Evaluating Multiple Hits and Rank Order

**Average Precision@K (AP@K)** combines precision at each position where a hit occurs:

\[
\operatorname{AP@K} =
\frac{1}{|R|}
\sum_{i=1}^{K} \operatorname{Precision@i}\cdot rel(i)
\]

If the ranking is shorter than K, trailing positions contribute 0. `MAP@K` is the mean `AP@K` across a question set with complete labels. This convention uses **total relevant documents** (`|R|`) as denominator, so unretrieved relevant documents penalize AP. Other literature uses different normalization such as `min(|R|, K)`; compare only figures using the same definition.

For example, when two retrievers share the same `Recall@5`, one placing the right sources at ranks 1, 2, 3 and the other at ranks 1, 3, 5, the first achieves higher AP. MAP is useful for comparing binary rankings with multiple hits, whereas MRR mainly reflects the first hit.

### 4.5. nDCG@K: When Labels Have Multiple Grades

With graded label `g_i` for the result at position `i`:

\[
\operatorname{DCG@K} =
\sum_{i=1}^{K}
\frac{2^{g_i}-1}{\log_2(i+1)}
\qquad
\operatorname{nDCG@K}=\frac{\operatorname{DCG@K}}{\operatorname{IDCG@K}}
\]

`IDCG@K` is the DCG of the ideal ordering (graded documents sorted in descending order). If `IDCG@K=0`, nDCG is undefined under this formula; separate cases with no relevant documents or define a transparent convention. For duplicate IDs, assign 0 gain to subsequent occurrences so duplication is never rewarded.

**Strength of nDCG:** a grade-3 document at rank 1 typically carries more weight than a grade-1 document at rank 1. **Limitation:** the score is sensitive to the graded rubric and label set, and cannot tell whether the model used the source correctly.

## 5. Hand Calculation on a Ranking and Seeing the Differences

Keep the example qrels: `R = {D10, D11, D12}`; graded: `D10→3`, `D11→2`, `D12→1`, `D17→0`, `D18→0`.

The retriever returns:

| Rank | ID | Binary Relevant | Grade | Precision up to Current Rank |
| ---: | --- | ---: | ---: | ---: |
| 1 | `D10` | 1 | 3 | `1/1 = 1.00` |
| 2 | `D17` | 0 | 0 | `1/2 = 0.50` |
| 3 | `D11` | 1 | 2 | `2/3 ≈ 0.667` |
| 4 | `D12` | 1 | 1 | `3/4 = 0.75` |
| 5 | `D18` | 0 | 0 | `3/5 = 0.60` |

With `K=3`:

- `Precision@3 = 2/3 ≈ 0.667`.
- `Recall@3 = 2/3 ≈ 0.667`.
- `Hit@3 = 1`, `RR@3 = 1` because `D10` is at rank 1.
- `AP@3 = (1 + 2/3) / 3 ≈ 0.556`; the denominator remains 3 because `D12` was missed in the top 3.

With `K=5`:

- `Precision@5 = 3/5 = 0.60`; `Recall@5 = 3/3 = 1.00`.
- `RR@5 = 1` remains unchanged.
- `AP@5 = (1 + 2/3 + 3/4) / 3 ≈ 0.806`.
- With the graded labels above, `DCG@5 = 7 + 3/log₂(4) + 1/log₂(5) ≈ 8.931`.
- `IDCG@5 = 7 + 3/log₂(3) + 1/log₂(4) ≈ 9.393`, giving `nDCG@5 ≈ 0.951`.

AP and nDCG are relatively high because direct evidence appears early; `Precision@5` is only 0.60 because two slots hold noisy documents. There is no contradiction: **each metric measures a different aspect**.

If `K=3` is used to build the final prompt, `D12` may be dropped; the answer risks missing the additional-approval condition. That is why `Recall@K` should be reported alongside ranking metrics.

## 6. Missing Labels, Duplicates, and Unanswerable Queries

### 6.1. Unjudged Differs from Irrelevant

Suppose only `D10,D11,D12,D17` are labeled, and a new retriever returns `D99`. If an expert has not inspected `D99`, it is **unjudged**. Automatically assigning `grade=0` penalizes the new model's precision, even though `D99` might hold valid evidence.

Three sensible options:

1. **Expand annotations:** pool top hits from candidate retrievers, deduplicate, and have reviewers label them. This is the preferred path for high-stakes conclusions.
2. **Report bounded metrics:** state “precision on judged results” alongside `judged@K`. This can still be biased if unjudged items are not distributed uniformly.
3. **Use assumption-explicit estimators:** advanced IR methods exist for incomplete judgments, but require stating the algorithm, sampling assumptions, and uncertainty. Do not casually label them standard `Recall@K`.

**Judgment coverage@K** is the fraction of top-K positions with known labels. It measures **completeness of the evaluation**, not retriever quality.

### 6.2. Duplicates and Identity

When a ranking is `[D10, D10, D11]`, slot-level scoring counts a hit on the first occurrence of `D10` and assigns 0 gain to the repeat. If you deduplicate before scoring and shift `D11` up to rank 2, the numbers change.

Keep two views:

- **Original ranking:** preserves actual positions to measure rank quality and wasted slots.
- **Normalized IDs:** used to compare against golden source IDs or fact coverage under a defined mapping rule.

Never switch duplicate-handling policies when comparing a baseline against a candidate. Standardize qrels granularity (chunk/source) before scoring.

### 6.3. No Answering Source Available

A question like “Does this policy apply to an office not mentioned in the documents?” may be labeled `answerable=false`. Returning any on-topic passage should not count as success. For such queries, measure the ability to **avoid unsupported sources**, abstain/ask for clarification, and count false evidence.

### 6.4. One Fact with Alternative Sources

If fact `F1` can be proven by `D10` **or** `D20`, finding both is unnecessary to answer. Conversely, if fact `F2` requires combining `D11` **and** `D12`, having `D11` alone is insufficient.

A supporting schema can define:

```json
{
  "fact_id": "F2",
  "acceptable_support_sets": [
    ["D11", "D12"],
    ["D30"]
  ]
}
```

Each inner list means **all** IDs inside it must appear with their evidence intact; inner lists are **OR** alternatives. This is **fact coverage**, distinct from `Recall@K` over document IDs. Report both separately when questions require multi-source reasoning.

## 7. Java Scorer with Qrels Validation

The following example uses **pure Java 17+**, with no Spring AI API dependency. The goal is to validate scoring rules first, then feed in rankings returned by a retriever or advisor. The scorer **requires exhaustive qrels** for gold-set metrics; encountering an unlabeled document in the top K throws an error rather than silently treating it as wrong.

```java
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.Set;

public final class RankedRetrievalEvaluator {
    private RankedRetrievalEvaluator() {}

    public record Scores(
            double precisionAtK,
            OptionalDouble recallAtK,
            OptionalDouble reciprocalRankAtK,
            OptionalDouble averagePrecisionAtK,
            OptionalDouble nDcgAtK) {}

    public static Scores score(
            List<String> ranking,
            Map<String, Integer> qrels,
            int k,
            boolean judgmentsExhaustive) {

        Objects.requireNonNull(ranking, "ranking");
        Objects.requireNonNull(qrels, "qrels");
        if (k < 1) throw new IllegalArgumentException("k must be >= 1");
        if (!judgmentsExhaustive) {
            throw new IllegalArgumentException(
                    "Incomplete qrels: cannot compute metrics as exhaustive ground truth");
        }
        if (qrels.values().stream().anyMatch(g -> g == null || g < 0)) {
            throw new IllegalArgumentException("Grade must be an integer >= 0");
        }

        Set<String> seen = new HashSet<>();
        int relevantCount = (int) qrels.values().stream()
                .filter(g -> g > 0).count();

        int hits = 0;
        double firstReciprocalRank = 0.0;
        double apNumerator = 0.0;
        double dcg = 0.0;

        for (int i = 0; i < Math.min(k, ranking.size()); i++) {
            String id = ranking.get(i);
            Integer grade = qrels.get(id);
            if (grade == null) {
                throw new IllegalArgumentException(
                        "Top-K document has no label: " + id);
            }

            // Duplicate IDs receive no extra gain, yet still occupy a slot.
            int countedGrade = seen.add(id) ? grade : 0;
            if (countedGrade > 0) {
                hits++;
                if (firstReciprocalRank == 0.0) {
                    firstReciprocalRank = 1.0 / (i + 1);
                }
                apNumerator += hits / (double) (i + 1);
            }
            double discount = Math.log(i + 2.0) / Math.log(2.0);
            dcg += (Math.pow(2.0, countedGrade) - 1.0) / discount;
        }

        // Ideal ordering from all positively labeled sources in qrels.
        List<Integer> idealGrades = qrels.values().stream()
                .filter(g -> g > 0)
                .sorted(Comparator.reverseOrder())
                .limit(k)
                .toList();
        double idealDcg = 0.0;
        for (int i = 0; i < idealGrades.size(); i++) {
            double discount = Math.log(i + 2.0) / Math.log(2.0);
            idealDcg += (Math.pow(2.0, idealGrades.get(i)) - 1.0)
                    / discount;
        }

        return new Scores(
                hits / (double) k,
                relevantCount == 0
                        ? OptionalDouble.empty()
                        : OptionalDouble.of(hits / (double) relevantCount),
                relevantCount == 0
                        ? OptionalDouble.empty()
                        : OptionalDouble.of(firstReciprocalRank),
                relevantCount == 0
                        ? OptionalDouble.empty()
                        : OptionalDouble.of(apNumerator / relevantCount),
                idealDcg == 0.0
                        ? OptionalDouble.empty()
                        : OptionalDouble.of(dcg / idealDcg));
    }
}
```

### Example Calculation Run

```java
Map<String, Integer> qrels = Map.of(
        "D10", 3, "D11", 2, "D12", 1, "D17", 0, "D18", 0);
List<String> ranking =
        List.of("D10", "D17", "D11", "D12", "D18");

var at3 = RankedRetrievalEvaluator.score(ranking, qrels, 3, true);
var at5 = RankedRetrievalEvaluator.score(ranking, qrels, 5, true);

System.out.println(at3.precisionAtK());               // ~0.667
System.out.println(at3.recallAtK().orElseThrow());      // ~0.667
System.out.println(at5.averagePrecisionAtK()
        .orElseThrow());                                // ~0.806
System.out.println(at5.nDcgAtK().orElseThrow());        // ~0.951
```

The calls above are an **illustrative snippet inside a method/test**; import `List` and `Map`. With `judgmentsExhaustive=true`, the scorer assumes `qrels` contains **every relevant document in the evaluation corpus** and labels for every result appearing in the top K. A five-entry `Map` suffices for this example's hypothetical corpus, **never assume it is exhaustive for a real repository**.

Code conventions:

- A duplicate ID earns gain only at its first occurrence; subsequent duplicates still consume slots.
- `Precision@K` uses denominator K, even when the retriever returns fewer than K hits.
- `Recall@K`, RR, AP, and nDCG are **not applicable** when there are no relevant items; never fold them into averages as 0 or 1.
- `AP@K` normalizes by the count of relevant documents in qrels, matching the formula defined in Section 4.
- When graded labels are used to derive binary relevance, the code treats `grade > 0` as relevant; production suites must record the conversion threshold in the rubric version.

This code teaches metric calculation and does not yet cover weighted facts, incomplete label sets, confidence intervals, or multi-turn tool-calling context. Those checks belong in a separate evaluation layer.

## 8. Integrating into Spring AI at the Right Boundary

In an application using `VectorStore`, the returned list of `Document`s can be converted into an ID ranking:

```java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

// Illustrative snippet inside a method with a configured vectorStore:
String question = "Who approves business travel, what is the deadline, and what are the exceptions?";

List<Document> hits = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query(question)
                .topK(5)
                .build());

List<String> rankedIds = hits.stream()
        .map(Document::getId)
        .toList();
Map<String, Integer> qrels = Map.of(
        "D10", 3, "D11", 2, "D12", 1, "D17", 0, "D18", 0);

var scores = RankedRetrievalEvaluator.score(
        rankedIds, qrels, 5, true);
```

This is illustrative code following the `VectorStore`, `SearchRequest.builder()`, and `Document` API shapes of Spring AI versions that support those names. Verify against your actual dependencies, especially since advisors may use different retrievers and filtering logic.

**Critical ID warning:** `Document.getId()` may be a **chunk ID** generated during ingestion/indexing. When the gold set is labeled at the source-document level such as `D10`, map back to `source_document_id` before scoring or convert qrels to the chunk level. Mismatched ID levels can yield a false `Recall@K` of 0.

### Measure the Retrieval Stage and Context Stage Separately

A RAG pipeline typically follows:

```text
query
  → initial retrieval candidates  (top 20)
  → permission / metadata filter
  → rerank                         (top 10)
  → selection / deduplication
  → context compression/token cut  (top 4 blocks with content)
  → ChatModel prompt
  → answer
```

To evaluate the **retriever** purely, score candidate IDs immediately after the retriever. To evaluate the **reranker**, score the post-rerank list with fixed K. If the goal is checking whether the model **received sufficient evidence**, inspect the **final context text** at the `ChatModel` call boundary. Never label a metric computed on the final prompt text as “retrieval recall” without distinguishing the stage.

When Spring AI uses a retrieval advisor, logging an isolated `similaritySearch` call outside the advisor does not necessarily reflect the list the advisor used, since the advisor may rewrite the query or apply filtering/reranking. Pull evidence from the exact instrumented stage in the running pipeline. Advisor metadata, when present, can only assert what its recording point actually observed.

### Testing RAG or Tool Calling

If the application calls tools to fetch data:

- Score retrieval metrics for a **search tool** when qrels and rankings exist;
- Evaluate **tool-selection correctness** and **argument correctness** separately for tool-call decisions;
- For tool data actually sent into subsequent model calls, verify **groundedness and citations** of the answer.

Do not equate successful tool invocation with `Precision@K` or `Recall@K`, since those metrics require a defined retrieval result set and matching labels.

## 9. Aggregating Metrics Across a Question Set Without Misleading Conclusions

Suppose a test set has three answerable questions, each evaluated at `K=3`:

| Case | Gold Relevant Count | Hits in Top 3 | Precision@3 | Recall@3 |
| --- | ---: | ---: | ---: | ---: |
| A | 1 | 1 | `1/3` | `1` |
| B | 3 | 2 | `2/3` | `2/3` |
| C | 5 | 2 | `2/3` | `2/5` |

**Macro recall** weights every question equally:

\[
\operatorname{MacroRecall@3} =
\frac{1 + 2/3 + 2/5}{3} \approx 0.689.
\]

**Micro recall** sums all hits and all gold relevant items across the set:

\[
\operatorname{MicroRecall@3} =
\frac{1+2+2}{1+3+5} = \frac{5}{9}\approx 0.556.
\]

The two numbers differ because case C has more relevant documents and thus weighs more heavily in micro recall. Neither is “universally right”: macro gives each question equal weight, while micro reflects the retrieval rate across the entire pool of golden sources. State the aggregation method explicitly, and exclude unanswerable cases from recall calculations.

**Macro precision@3** in this example is `(1/3 + 2/3 + 2/3)/3 = 5/9 ≈ 0.556`. With constant K and all three cases returning full slot counts, micro precision is also `5/9`; if K varies per case or another denominator rule is used, results can differ.

### Measure by Cohort and Uncertainty

Report case counts and metrics broken down by:

- Single-source and multi-source questions;
- Negation, conditional, and exception questions;
- Queries requiring exact keywords or product codes;
- Newly updated documents, stale documents, and unanswerable questions;
- Access permissions/tenant, language, and query length.

On small test sets, a few percentage points of difference can stem from a handful of cases. When comparing two retrievers on the **same** questions, you can use paired bootstrap over `case_id` to estimate confidence intervals for metric differences. Do not compute confidence intervals across millions of chunks as if they were independent questions.

## 10. Designing Regression Evaluation Before and After Pipeline Changes

### 10.1. Freeze Variables and Record Versions

For each run, store at minimum:

| Information | Purpose |
| --- | --- |
| `run_id`, `case_id`, `trace_id` | Link scores to the query and trace |
| `qrels_version`, `corpus_version` | Keep gold set and source data aligned |
| `retriever_version`, `index_version` | Explain embedding, chunking, and hybrid search changes |
| `reranker_version`, `filter_version` | Isolate stage changes and access-control rules |
| `K`, duplicate policy, unjudged policy | Guarantee compared numbers share the same definition |
| `prompt_version`, `model_version` | Connect retrieval changes to final answer impact |
| `ranked_ids` and stage | Analyze per-query reasons for metric gains or drops |

Run both versions on the **same questions and same conditions** when measuring retrieval changes. If the corpus or access permissions changed, state clearly that this is no longer a “retriever-only” comparison.

### 10.2. Set Conditional Thresholds

There is no universal threshold such as “Recall@5 must always exceed 90%.” For policy tasks where missing an exception is costly, you might require:

- No drop in `Recall@K` vs. baseline across the holdout set;
- Coverage of **mandatory facts** meets a dedicated threshold for high-risk groups;
- No significant regression in `nDCG@K` or `MRR@K` on single-source queries;
- p95 latency, tokens, and cost stay within approved operational budgets.

These criteria must align with test set size, label reliability, and business cost of errors. Improving `Recall@20` while raising latency and hurting groundedness may not be worth shipping.

### 10.3. Combining Evaluation with Observability

Example single-case record (hypothetical data):

```json
{
  "run_id": "rag-test-v8",
  "case_id": "travel-approval-001",
  "trace_id": "trace-example-100",
  "qrels_version": "qrels-v2",
  "corpus_version": "travel-policy-v3",
  "retriever_version": "hybrid-v8",
  "observation_stage": "post_rerank",
  "k": 5,
  "ranked_ids": ["D10", "D17", "D11", "D12", "D18"],
  "metric_policy": {
    "binary_threshold": 1,
    "precision_denominator": "k",
    "duplicate_gain": "first_occurrence_only",
    "unjudged": "error"
  },
  "precision_at_k": 0.6,
  "recall_at_k": 1.0,
  "ap_at_k": 0.805556,
  "ndcg_at_k": 0.9508,
  "retrieval_latency_ms": 87,
  "model_input_tokens": 1320,
  "model_output_tokens": 170,
  "answer_groundedness": "PARTIAL"
}
```

Traces and metrics help trace changes: did the reranker promote `D12` from rank 10 to rank 4, did token trimming drop it from context, and did extra sources increase model latency? Token usage and cost depend on the model/provider and pricing at execution time, so record the version/pricing sheet when estimating spend.

Do not put sensitive questions or document contents into span attributes or metric labels; typically store only counts, states, versions, fingerprints, and necessary IDs in access-controlled storage. Never use `case_id` or `trace_id` as high-cardinality labels on time-series metrics.

## 11. When Retrieval Metrics Look Good Yet Answers Remain Wrong

Suppose `Recall@5 = 1` and `nDCG@5 = 0.95` on the policy example, yet the model still returns the wrong approver. Separate three possibilities:

1. **Retrieval found it, but context dropped the source:** Reranking, token limits, compression, or templates dropped the sentence “approved by the department head.”
2. **Context had full evidence, but the model misused it:** Prompt/model added unsupported info; evaluate groundedness, factual correctness, and citation accuracy on the **final content**.
3. **Labels/qrels are wrong:** Labels were built against an old policy version, wrong user permissions, or annotators missed an exception.

A controlled experiment keeps the same prompt/model and runs generation with **retrieved context** vs. **oracle context** (passages verified by reviewers as complete). If oracle context fixes the error, focus on retrieval/context assembly; if both fail, investigate generation or ground-truth data quality. Results are diagnostic rather than absolute proof, since ordering and context length also have effects.

## 12. Pre-Publication Metric Checklist

| Check Question | If It Fails |
| --- | --- |
| Do qrels match the ranking's ID granularity? | Fix chunk/source mapping before measuring |
| Do corpus and access permissions match the gold set version? | Re-freeze data and labels |
| Are all top-K items labeled, or is an unjudged policy defined? | Expand annotations / document limitations |
| Are denominators for Precision@K and AP@K documented? | Lock the formula and retest |
| Are duplicate/tie/fewer-than-K-hit conventions defined? | Define and keep constant across all runs |
| Are unanswerable questions separated? | Evaluate them via abstention/no-evidence criteria |
| Are K, question count, cohorts, and micro/macro reported? | Add before comparing percentages |
| Are retrieval stage, prompt version, and model version attached? | Add provenance/trace |
| Were regressed cases and final context inspected? | Do not conclude RAG root causes yet |

## 13. Practice Exercise

A leave-request QA system is evaluated with these hypothetical sources:

| ID | Content | Graded Label |
| --- | --- | ---: |
| `P01` | Employee's annual leave total | 3 |
| `P02` | Rules for submitting long leave requests | 2 |
| `P03` | Approver for leave requests | 1 |
| `P08` | Holiday schedule, does not directly answer | 0 |
| `P09` | Calendar reminder message | 0 |

Gold binary relevant set is `{P01, P02, P03}`. Retriever X returns `[P01, P08, P02, P09, P03]`; retriever Y returns `[P02, P03, P01, P08, P09]`.

**Tasks:**

1. Compute `Precision@3` and `Recall@3` for X and Y.
2. Compute `RR@3`. Explain why RR fails to clearly distinguish these two systems.
3. Compute `AP@3` using the lesson's convention. Which system surfaces more right evidence earlier?
4. Using graded labels 3, 2, 1, compute or predict which system achieves higher `nDCG@3`. Does the ranking match `Recall@3`?
5. If `P03` changes to “unjudged” because a new revision has not been reviewed yet, can you still report `Recall@3` as before?
6. If Y's final prompt truncates away `P03`, which retrieval metric reveals this?

### Suggested Answers

1. X: top 3 contains `P01, P02`, so `Precision@3 = 2/3`, `Recall@3 = 2/3`. Y: all three sources are in top 3, so `Precision@3 = 3/3 = 1`, `Recall@3 = 3/3 = 1`.
2. Both X and Y have a hit at rank 1, so `RR@3 = 1`. RR does not reflect the second or third hits.
3. X has relevant hits at ranks 1 and 3: `AP@3 = (1 + 2/3)/3 ≈ 0.556`. Y has three consecutive relevant hits: `AP@3 = (1+1+1)/3 = 1`. Y places right sources earlier.
4. **X has higher `nDCG@3`**, despite lower recall: X places `P01` (grade 3) at rank 1 and `P02` (grade 2) at rank 3, giving `DCG@3 = 7 + 3/log₂(4) = 8.5`. Y places `P02` (grade 2), `P03` (grade 1), `P01` (grade 3), giving `DCG@3 = 3 + 1/log₂(3) + 7/log₂(4) ≈ 7.131`. `IDCG@3 = 7 + 3/log₂(3) + 1/log₂(4) ≈ 9.393`. Thus X's `nDCG@3 ≈ 0.905` and Y's `≈ 0.759`. This illustrates that **a system with higher Recall@3 can still have lower nDCG@3** by ranking the most important source later.
5. You cannot claim qrels remain exhaustive if `P03`'s label is unverified. Re-verify the version and label it, or report bounded results without treating unjudged as irrelevant.
6. **No retrieval metric computed from ranked IDs** proves a document survived into the final prompt. You must measure **final-prompt evidence coverage** and inspect the actual context sent to the model.

## Key Takeaways

- **Choose metrics by labels and goals:** precision/recall require reliable binary labels; MRR fits finding the first hit; MAP evaluates multiple ordered hits; nDCG requires graded labels.
- **Without a proper gold set, precision/recall are unreliable:** similarity scores, token counts, or fluent outputs cannot replace qrels.
- **Lock down conventions:** K, denominators, duplicates, unjudged items, ties, chunk/source unit, corpus/version, and aggregation method.
- **Report both completeness and rank position:** high Hit/MRR can hide missed mandatory sources; high Recall can bring noise and cost.
- **Verify end-to-end:** retrieval metrics must connect with final-context coverage, groundedness, factual correctness, traces, latency, tokens, and cost when evaluating Spring AI applications.
