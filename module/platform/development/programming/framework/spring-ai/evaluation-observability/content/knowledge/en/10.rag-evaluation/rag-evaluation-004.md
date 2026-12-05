# Evaluating Relevance and Coverage of Retrieved Documents in RAG

> **Chapter:** RAG Evaluation  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and RAG and tool-calling tests; while tracking metrics, traces, cost, and latency to pinpoint root causes of quality regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Determine the criteria for whether a document or chunk **is relevant** to a question, distinguishing topical relatedness from **containing evidence that resolves the question**.
2. Distinguish **retrieved document coverage** from **required-fact coverage**, and from the amount of evidence **actually placed into the final prompt**.
3. Compute and interpret `Precision@K`, `Recall@K`, `Hit@K`, `MRR@K`, and `nDCG@K`; select metrics by question type rather than applying one metric to every goal.
4. Build labeled evaluation datasets, design regression tests, and analyze the impact of chunking, reranking, filtering, and context budgets.
5. Structure measurements in a Spring AI application and correlate results with traces, metrics, tokens, latency, cost, and answer quality.

## 1. Relevance and Coverage Solve Two Different Problems

In Retrieval-Augmented Generation (RAG), the retriever takes a question and finds data segments for the language model to use as evidence. A system can retrieve chunks that are all **on-topic** yet **miss an essential condition**, or retrieve enough evidence mixed with too many unnecessary passages.

- **Relevance:** Do the retrieved results actually help answer the question? Are they direct evidence, partially helpful, merely topical, or completely irrelevant?
- **Coverage:** Out of **all required sources or facts**, how many did the retriever surface? Did it miss one part of the question, an exception, or a reasoning step?
- **Ranking quality:** Does key evidence appear early enough in `topK` to survive context limits and avoid being drowned out by noise?

```mermaid
flowchart LR
    Q["Question"] --> R["Retriever"]
    R --> C["Candidates + rank"]
    C --> E1["Query-level relevance"]
    C --> E2["Required source/fact coverage"]
    C --> F["Filter / rerank / token budget"]
    F --> P["Actual context sent to model"]
    P --> E3["Final-context coverage"]
    P --> L["LLM generates answer"]
    L --> E4["Groundedness / correctness"]
```

**Do not conflate:** High `Recall@K` at the retrieval layer **does not guarantee** sufficient evidence reaches the final prompt; a prompt with sufficient evidence **does not guarantee** the model interprets it accurately. Therefore, this lesson focuses first on *measuring retrieved documents*, then shows how to check coverage after context assembly.

### Running Example

Suppose an enterprise has a **hypothetical** business travel policy:

| Document ID | Core Content | Role for the Question |
| --- | --- | --- |
| `D01` | Must submit request **at least 3 business days** in advance | Evidence for the deadline |
| `D02` | **Department head** approves the request | Evidence for the approver |
| `D03` | If expenses exceed the cap, **finance approval** is also required | Evidence for the exception condition |
| `D07` | Maximum meal allowance is 150,000 VND | Same topic, does not answer the question |
| `D08` | How to book a hotel room | Same topic, does not answer the question |

Question to answer:

> “How far in advance must a travel request be submitted, who approves it, and when is additional approval required?”

The **complete evidence** set is `R = {D01, D02, D03}`. With `K = 5`, the retriever returns in order:

```text
rank:          1      2      3      4      5
document:     D01    D07    D02    D08    D03
relevant?:     ✓      ✗      ✓      ✗      ✓
```

The system found all three required sources in the top five results, but two noisy hits took up rank positions and could consume tokens. If the prompt takes only the top three results, the model will lack `D03` to explain when additional approval is needed.

## 2. “Relevant Document” Must Be Defined Before Scoring

The word “relevant” has at least three interpretations. To compare models, embeddings, or pipelines, choose a consistent definition:

| Level | Suggested Name | Illustrative Label | Example |
| --- | --- | ---: | --- |
| Not relevant | Irrelevant | 0 | Network deployment technical doc when asked about travel requests |
| Topical only | Topical | 1 | `D07` talks about meal allowances without proving deadline/approver |
| Partially helpful evidence | Partially answer-bearing | 2 | `D02` confirms the approver without stating the deadline |
| Direct and essential | Highly answer-bearing | 3 | Passage clearly provides the exact requested info, including applicability conditions |

This is an **illustrative rubric**; levels 0–3 are not a mandatory standard scale from Spring AI. In multi-part questions, `D01`, `D02`, and `D03` can all be marked **relevant at the binary level** because each contributes a required fact; graded levels 1–3 depend on the business rubric.

Two labeling strategies:

- **Binary relevance:** `relevant=true/false`. Fits `Precision@K`, `Recall@K`, `Hit@K`, `MRR@K`, and clear pass/fail test suites.
- **Graded relevance:** levels 0–3 or another scale. Fits `nDCG@K` when you want to prioritize documents that directly answer over partially supportive ones.

In RAG systems, prefer **answer-bearing** criteria over mere semantic similarity. Embeddings may rank `D07` very high because it shares the “business travel” topic, whereas `D03` holds the expense condition actually needed to answer the question.

### Watch Out for Negations, Conditions, and Versions

A chunk stating “The department head approves” is incomplete if the very next sentence states an exception: “except in case X, which requires director approval.” Chunking that splits the exception into another chunk can make the answer misleading. When labeling, inspect **scope of applicability**, **effective period**, and **access permissions**.

A document with accurate content that has expired should not be treated as valid evidence for a question about current policy. Conversely, if the question asks about last year's version, the older document may be relevant. Labels must depend on the question and context.

## 3. Designing a Golden Dataset

To compute `Recall@K`, you must know which documents are *expected to be found*. Inspecting only what the system returns cannot yield reliable recall.

A test case may contain:

```json
{
  "case_id": "travel-policy-001",
  "question": "How far in advance must a travel request be submitted, who approves it, and when is additional approval required?",
  "corpus_version": "travel-policy-v3",
  "relevant_document_ids": ["D01", "D02", "D03"],
  "required_facts": [
    {
      "fact_id": "F1",
      "description": "Submit at least 3 business days in advance",
      "supporting_document_ids": ["D01"]
    },
    {
      "fact_id": "F2",
      "description": "Department head approves",
      "supporting_document_ids": ["D02"]
    },
    {
      "fact_id": "F3",
      "description": "Exceeding the cap requires finance approval",
      "supporting_document_ids": ["D03"]
    }
  ],
  "answerable": true,
  "tags": ["multi-part", "policy", "conditional-rule"]
}
```

### Decisions to Lock Down When Labeling

1. **Unit of comparison:** Label at `source_document_id`, `chunk_id`, or `passage` level? If golden labels are at the source-document level, map all chunks back to their source before scoring.
2. **Equivalent alternative documents:** If both `D03` and `D09` state the same valid rule, must both be found? For fact coverage, **either one** may suffice; for source auditing, requirements may differ.
3. **Multiple sources supporting one fact:** When a statement requires synthesizing two sources to conclude, store `support_sets` or conditional relations, not just a flat list.
4. **Unanswerable questions:** `answerable=false` requires a rubric evaluating refusal to speculate, rather than trying to compute recall with a denominator of 0.
5. **Corpus/index version:** The golden document set must match the data and access permissions active when tests run. If only part of the corpus is labeled, “precision” can look artificially low when unjudged hits are counted as wrong.
6. **Reviewers:** Domain experts should review at least high-stakes cases and annotator disagreements.

Split datasets into **train/tuning**, **validation**, and **holdout test** if using this data to tune prompts or retrievers. Avoid choosing `topK` on the exact same set used to report final results.

### The Incomplete Labels Problem

With large repositories, annotators rarely inspect every document. An unjudged passage **does not mean** irrelevant. You can apply *pooling*: gather top results from multiple retrievers, deduplicate them, have reviewers judge them, and expand labels incrementally.

When reporting, include `judgment_coverage` (fraction of results judged), the handling policy for *unjudged* documents, and the number of affected cases. Do not compare precision between two models if one surfaces many unjudged results that are both treated as wrong by default.

## 4. Metrics for Retrieval Relevance

For a given question, let:

- `R`: set of *relevant* document IDs per golden labels; assume at least one element.
- `L = [d₁, d₂, ..., dₘ]`: ordered list of IDs returned by the retriever, with duplicate handling defined.
- `TopK(L)`: up to the first `K` results, `K > 0`.
- `hits(K)`: number of results in `TopK(L)` considered relevant, using the same ID unit as `R`.

| Metric | Formula or Rule | What It Tells You | Limitation |
| --- | --- | --- | --- |
| **Precision@K** | `hits(K) / K` | Share of top slots occupied by relevant sources | Does not indicate how much evidence is still missing |
| **Recall@K** | `hits(K) / size(R)` | Share of relevant corpus sources found | Requires reliable ground-truth `R` |
| **Hit@K** / Success@K | `1` if `hits(K) > 0`, else `0` | Whether at least one useful source was found | Too easy for multi-source questions |
| **Reciprocal Rank@K** | `1/r` where `r` is the position of the first relevant source in top K; `0` if none | How early the first right document appears | Ignores second, third, ... relevant sources |
| **MRR@K** | Mean Reciprocal Rank@K across the question set | How early first evidence appears across the whole test suite | Does not reflect source completeness |
| **nDCG@K** | `DCG@K / IDCG@K` with graded labels | Rewards placing more useful sources at higher ranks | Depends on graded rubric and handling of zero ideal gain |

> In the table, `|R|` denotes the **number of elements in set R**. These formulas use the convention where the denominator of `Precision@K` is K even if the retriever returns fewer than K results; some systems use the actual returned count as the denominator, so declare the convention before comparing.

For graded relevance `relᵢ ≥ 0`, the standard formula is:

\[
DCG@K = \sum_{i=1}^{K}\frac{2^{rel_i}-1}{\log_2(i+1)}, \qquad
nDCG@K = \frac{DCG@K}{IDCG@K}.
\]

`IDCG@K` is the `DCG@K` when results are sorted by descending relevance. If `IDCG@K = 0`, nDCG is undefined by the formula above; the evaluation system must specify whether such cases are excluded or assigned a defined value.

### Manual Calculation on the Travel Example

Golden set: `R = {D01, D02, D03}`; results `[D01, D07, D02, D08, D03]`.

| Metric | Top 3 | Top 5 |
| --- | ---: | ---: |
| Relevant sources found | 2 | 3 |
| `Precision@K` | `2/3 ≈ 0.667` | `3/5 = 0.60` |
| `Recall@K` | `2/3 ≈ 0.667` | `3/3 = 1.00` |
| `Hit@K` | `1` | `1` |
| `Reciprocal Rank@K` | `1/1 = 1` | `1/1 = 1` |

Using **a separate graded scale** scoring `1` for each answer-bearing document and `0` for `D07, D08`, relevant positions at `1, 3, 5` yield `nDCG@5 ≈ 0.885`; the ideal order places all three relevant results first. This is an illustrative scale distinct from the 0–3 rubric in Section 2 and should be documented explicitly if used in a real test suite.

**How to read it:** Increasing `K` from 3 to 5 raises **Recall to 100%** while **Precision drops from ~66.7% to 60%**, and can increase tokens and latency. There is no single optimal `K` for every system; weigh cost against answer quality.

### Precision Is Not Always Per-Chunk Answer Relevance

A retriever might fetch five passages all about business travel, yet only three contribute to the specific answer. If labeled by “same topic,” the system could score `Precision@5 = 1` and hide noise. Explicitly declare the label type:

- **Topical precision:** results discuss the domain the user asked about.
- **Answer-bearing precision:** results actually contain the facts/conditions required to answer.

When the goal is improving RAG quality, **answer-bearing precision** usually provides stronger diagnostic signal.

## 5. Document Coverage Differs from Fact Coverage

`Recall@K` typically measures coverage of **labeled documents**. However, RAG must generate answers grounded in **facts or conditions**. These two types of coverage can diverge.

### 5.1. Document Coverage

`DocumentCoverage@K = |TopK(L) ∩ R| / |R|` where `R` is the set of golden document IDs. This metric is easy to understand, but sensitive to chunking, duplication, and document labeling.

For example, if `D01` states both the deadline and the approver while `D02` merely repeats the deadline, missing `D02` can yield low document recall even though all needed facts are present in `D01`.

### 5.2. Fact Coverage / Answer Evidence Coverage

Let `F = {F1, F2, ..., Fn}` be the set of facts required in the answer. A fact `Fi` is considered **covered** if reliable, valid, and authorized evidence for it exists among the passages under inspection. Then:

\[
FactCoverage = \frac{\text{number of required facts with sufficient evidence}}{\text{total number of required facts}}.
\]

For the travel question:

| Fact | Required Evidence | In Top 3? | In Top 5? |
| --- | --- | --- | --- |
| `F1`: 3-day deadline | `D01` | Yes | Yes |
| `F2`: department head approves | `D02` | Yes | Yes |
| `F3`: over-cap needs finance approval | `D03` | No | Yes |
| **Fact coverage** | | **2/3** | **3/3** |

In this simple example, document recall and fact coverage happen to be equal because each source maps to one fact. In practice, one source may support multiple facts or one fact may require combining multiple sources, causing the two metrics to diverge.

### 5.3. Facts Requiring Multiple Sources

Suppose we must answer “Is expense X reimbursable?” using two sources:

- `D10` states “Expense X is in the reimbursable category.”
- `D11` states “Reimbursable only with a receipt.”

Fact `F4` (“Reimbursable when a receipt is provided”) requires **both `D10` and `D11` simultaneously**. If only `D10` is found, the system **must not mark F4 as covered**, even though partial evidence was found. A schema can express this as:

```json
{
  "fact_id": "F4",
  "description": "Expense X is reimbursable with a valid receipt",
  "acceptable_support_sets": [
    ["D10", "D11"],
    ["D12"]
  ]
}
```

Here `[D10, D11]` means **both must be present**, whereas `[D12]` is another document verified to contain the complete rule; any one complete support set satisfies `F4`. If sources conflict, add precedence rules by version and authority rather than marking covered solely by ID presence.

### 5.4. Context Coverage at the Final Prompt

A pipeline may retrieve `D03` at rank 5 yet pass only `D01, D07, D02` into the prompt because of `topK=3` or a token budget. We should track:

- **Retrieval fact coverage:** how many facts have evidence in retriever results.
- **Selected-context fact coverage:** how many facts have evidence in chunks after filtering/reranking/selection.
- **Final-prompt fact coverage:** how many facts remain supported by the **text actually sent to `ChatModel`** after all truncation, compression, and templating.

If `D03` appears in the selected list yet the passage containing the exception is truncated out of the prompt, **final-prompt coverage must not be marked sufficient**. Metadata listing only `chunk_id` does not prove the necessary condition reached the model.

## 6. Pitfalls When Evaluating Relevance and Coverage

### 6.1. Duplicate Chunks or Sources

If `D01` is split into several near-identical chunks, the top 5 might be `[D01#1, D01#2, D01#3, D07, D02#1]`. When golden labels are at the **source document level**, map chunks to `source_document_id` and define deduplication rules; never count three chunks of `D01` as three independent sources.

Two distinct evaluation modes make sense:

1. **Chunk-level evaluation:** each chunk is an item; golden labels are also at chunk level. Measures ability to find the exact passage.
2. **Document-level evaluation:** map all chunks to their source, deduplicate consistently, and measure ability to find the right original documents.

Also preserve the raw ranking to measure **wasted slots and tokens caused by duplicates**, since deduplicating for metric computation can mask real operational effects.

### 6.2. Guessing Coverage from Similarity Scores

Cosine similarity or reranker scores **are not probabilities of valid evidence**. A chunk with a high search score that misses the word “not” or an exception can cause serious errors. Relevance should be evaluated by content against the question, either manually or via a judge with a clear rubric.

### 6.3. Unauthorized or Outdated Sources

When a user belongs to tenant A, a document restricted to tenant B must be excluded even if on-topic and containing the answer. The set `R` for recall scoring must be restricted to **sources authorized for that query**, not the entire corpus as denominator.

When multiple policy versions conflict, record `document_revision`, `effective_date`, and index version; when the target is current policy, prioritize currently effective evidence.

### 6.4. Unanswerable Questions

When `R = ∅`, the `Recall@K` formula has a denominator of 0 and is **undefined** under standard definitions. Do not assign 100% or 0% and mix it into average recall. Separate these into an **unanswerable/no-evidence** test suite that measures detection of missing basis and refusal to speculate.

### 6.5. LLM-as-a-Judge Can Be Wrong

An LLM can score relevance, label fact coverage, or explain facts without manual effort on every item. However, a judge may miss negations, exception clauses, outdated-version conflicts, or score purely on “same topic.” When using a judge:

- Pin the rubric, prompt, and judge version; require quoting supporting evidence spans for each label.
- Calibrate against a sample scored by domain experts and inspect disagreements.
- Keep an `unjudged` state when evidence is insufficient; do not turn missing labels into `irrelevant`.
- Document how to handle judge refusals, errors, or low confidence.

## 7. Implementing Library-Independent Metrics in Java

Metric computation should operate on **normalized IDs** and ordered lists, decoupled from the retriever library so it applies equally to vector search, hybrid search, or rerankers. The Java 17+ example below computes `Precision@K`, `Recall@K`, `Hit@K`, and Reciprocal Rank, handling queries without golden relevant IDs separately:

```java
import java.util.List;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.Set;

public final class RetrievalMetrics {
    private RetrievalMetrics() {}

    public record Scores(
            double precisionAtK,
            OptionalDouble recallAtK,
            boolean hitAtK,
            double reciprocalRankAtK) {}

    public static Scores score(
            List<String> rankedIds, Set<String> relevantIds, int k) {
        Objects.requireNonNull(rankedIds, "rankedIds");
        Objects.requireNonNull(relevantIds, "relevantIds");
        if (k < 1) {
            throw new IllegalArgumentException("k must be >= 1");
        }

        // Convention: deduplicate IDs before taking top K.
        // When measuring slots wasted by duplicate chunks, record raw ranking separately.
        List<String> topK = rankedIds.stream()
                .distinct()
                .limit(k)
                .toList();

        long hits = topK.stream().filter(relevantIds::contains).count();
        double precision = hits / (double) k;
        OptionalDouble recall = relevantIds.isEmpty()
                ? OptionalDouble.empty()
                : OptionalDouble.of(hits / (double) relevantIds.size());

        double rr = 0.0;
        for (int i = 0; i < topK.size(); i++) {
            if (relevantIds.contains(topK.get(i))) {
                rr = 1.0 / (i + 1);
                break;
            }
        }
        return new Scores(precision, recall, hits > 0, rr);
    }

    public static void main(String[] args) {
        List<String> ranked = List.of(
                "D01", "D07", "D02", "D08", "D03");
        Set<String> relevant = Set.of("D01", "D02", "D03");

        Scores at3 = score(ranked, relevant, 3);
        Scores at5 = score(ranked, relevant, 5);

        System.out.println("P@3 = " + at3.precisionAtK());
        System.out.println("R@3 = " + at3.recallAtK().orElseThrow());
        System.out.println("P@5 = " + at5.precisionAtK());
        System.out.println("R@5 = " + at5.recallAtK().orElseThrow());
    }
}
```

Output:

```text
P@3 = 0.6666666666666666
R@3 = 0.6666666666666666
P@5 = 0.6
R@5 = 1.0
```

**Conventions that must be documented:** `score` deduplicates IDs before taking `K`; `Precision@K` uses K as denominator; `Recall@K` returns `OptionalDouble.empty()` when there are no golden documents. If the application has multiple distinct chunks per source, map `chunk_id → source_document_id` before calling when measuring document-level metrics.

### Connecting Spring AI Retrieval to Measurement

In Spring AI versions providing `VectorStore`, `SearchRequest.builder()`, and `Document.getId()`:

```java
import java.util.List;
import java.util.Set;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

// Illustrative snippet inside a method when a VectorStore is available.
String question = "When must a travel request be submitted, and who approves it?";

List<Document> documents = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query(question)
                .topK(5)
                .build());

// Valid only if Document IDs match the IDs in the golden dataset.
// With chunking, normalize to consistent source IDs or chunk IDs.
List<String> ids = documents.stream()
        .map(Document::getId)
        .toList();

RetrievalMetrics.Scores scores = RetrievalMetrics.score(
        ids, Set.of("D01", "D02", "D03"), 5);
```

This is an **illustrative integration snippet**, not a standalone runnable Java file: place it inside a method with a configured `VectorStore` and corresponding test fixtures. Method/constructor names and `Document` return behavior can vary across Spring AI versions; check your dependencies before use.

If RAG runs **inside an advisor**, a standalone `VectorStore` call may **not reproduce** the exact steps executed by the advisor (query rewriting, filtering, reranking, metadata, token budget). To evaluate the real pipeline, record the ID list at the exact stage of the advisor in use and pass it to `RetrievalMetrics`; remember to distinguish retrieved IDs from final-prompt evidence.

### Testing Metric Calculations

At a minimum, verify these cases:

| Input | Expected |
| --- | --- |
| `R={D01,D02,D03}`, `L=[D01,D07,D02,D08,D03]`, `K=3` | `P@3=2/3, R@3=2/3, Hit=1, RR=1` |
| Same R, L, `K=5` | `P@5=3/5, R@5=1, Hit=1, RR=1` |
| `R={D01}`, `L=[D09,D08]`, `K=2` | `P=0, R=0, Hit=0, RR=0` |
| `R=∅` | Recall **undefined**, test separately as unanswerable case |
| Duplicates `[D01,D01,D02]` | Apply deduplication or slot-level rule consistently, **never switch rules between versions** |

Avoid writing tests that merely mirror arithmetic lines; prioritize boundary cases that alter conclusions, especially ID mismatches, incomplete labels, duplicate documents, and truncated context.

## 8. Measuring Conditional Fact Coverage in Java

Document recall cannot capture every evidential relationship. When a test case declares valid alternative support sets, you can score fact coverage by checking whether each fact has **at least one complete support set**.

```java
import java.util.List;
import java.util.Set;

public final class FactCoverageMetrics {
    private FactCoverageMetrics() {}

    public record RequiredFact(
            String id,
            List<Set<String>> acceptableSupportSets) {}

    public static double coverage(
            List<RequiredFact> requiredFacts,
            Set<String> availableDocumentIds) {
        if (requiredFacts.isEmpty()) {
            throw new IllegalArgumentException(
                    "Cannot compute coverage when requiredFacts is empty");
        }
        long covered = requiredFacts.stream()
                .filter(fact -> fact.acceptableSupportSets().stream()
                        .filter(sources -> !sources.isEmpty())
                        .anyMatch(availableDocumentIds::containsAll))
                .count();
        return covered / (double) requiredFacts.size();
    }
}
```

**Meaning:** a fact can be supported by `{D10,D11}` *or* `{D12}`. This logic measures **ID-level coverage** and does not yet inspect truncated content or conflicting text. For final-prompt coverage, `availableDocumentIds` should include only sources whose **actual passage proving the fact** remains in the outgoing prompt; truncated cases require text/claim verification rather than IDs alone.

When facts carry different importance weights (for instance, legal exceptions outweigh background descriptions), you can compute **weighted fact coverage** using weights confirmed by domain experts. Store the formula, weights, and thresholds alongside the rubric version.

## 9. Using Metrics to Tune the Retrieval Pipeline

A sound experiment varies only one or a few controlled variables so you know why results shifted:

| Experimental Variable | Risk / Trade-off to Measure | Metrics to Check |
| --- | --- | --- |
| Increasing `topK` | Recall may rise, while noise and tokens increase | `Recall@K`, `Precision@K`, final-context coverage, latency |
| Chunk size / overlap | Too small loses conditions; too large lowers precision and inflates context | Passage relevance, fact coverage, context tokens |
| Embedding or index version | Changes ranking and hits | `Recall@K`, `nDCG@K`, stability across query groups |
| Hybrid search BM25 + vector | Helps queries with exact codes or terminology | Recall on lexical/entity cohorts; Precision |
| Reranker | Pushes right sources higher but may drop secondary evidence | `MRR`, `nDCG`, post-rerank `Recall@K` |
| Metadata / ACL filter | Enforces permissions and version filtering; bad filters drop needed sources | Recall on **authorized** corpus, access correctness |
| Query rewrite | Helps ambiguous queries but risks intent drift | Fact coverage, query drift cases |
| Token budget / context compression | Saves tokens but may drop negations/exceptions | Final-prompt fact coverage, groundedness, cost |

### Experiment A: Score the Retriever Independently

Freeze the test suite, corpus, access permissions, and labels; run the retriever with several `topK`, chunking, or rerank configurations. Save ordered lists and normalized IDs. Compare by group: single-source, multi-source, conditions/exceptions, rare keywords, and unanswerable questions.

### Experiment B: Score After Context Assembly

Keep retrieved candidates fixed; vary document selection and truncation rules. Record the **actual segments entering the model** and measure fact coverage on those final segments. This catches cases where search succeeds but evidence is lost during prompt assembly.

### Experiment C: Oracle Context

Run generation twice with the same prompt/model:

1. Context supplied by the current pipeline.
2. **Oracle context:** passages verified by reviewers to contain all evidence needed for the question.

If the answer fails with current context yet succeeds with oracle context, the issue likely lies in retrieval or context assembly. If it still fails with oracle context, inspect model reading/inference capability, prompt design, formatting, and citations. Control for ordering, context length, and model variance when interpreting results.

### Do Not Optimize a Single Metric

Running `topK=20` can achieve high recall while making the context noisy, inflating input tokens, and exceeding latency budgets. The operational goal is balancing **sufficient evidence**, **low noise**, **trustworthy answers**, and **acceptable cost**.

## 10. Reporting Evaluation Alongside Observability

In Spring AI, you can instrument retrieval at the `VectorStore` call or inside the corresponding advisor, combined with Micrometer/Tracing according to your active configuration. Tag each case with `run_id`, `case_id`, and `trace_id` when available.

Suggested evaluation record:

```json
{
  "run_id": "rag-eval-2026-11-27",
  "case_id": "travel-policy-001",
  "question_group": "multi-part",
  "corpus_version": "travel-policy-v3",
  "index_version": "policy-index-v6",
  "retriever_version": "hybrid-rerank-v2",
  "prompt_version": "answer-v4",
  "model_version": "model-a",
  "k": 5,
  "retrieved_document_ids": ["D01", "D07", "D02", "D08", "D03"],
  "relevant_document_ids": ["D01", "D02", "D03"],
  "precision_at_k": 0.6,
  "recall_at_k": 1.0,
  "hit_at_k": 1,
  "reciprocal_rank_at_k": 1.0,
  "final_prompt_fact_coverage": 0.6667,
  "retrieval_latency_ms": 76,
  "model_input_tokens": 1850,
  "model_output_tokens": 180,
  "answer_groundedness": "PARTIAL",
  "prompt_manifest_ref": "audit://run-01/case-01"
}
```

The latency, token, and score values in this JSON are **illustrative only**. `final_prompt_fact_coverage` in the example assumes the prompt kept only two of the three required facts even though retrieval found all three documents.

| Layer | Telemetry Worth Tracking | Diagnostic Value |
| --- | --- | --- |
| Retrieval | `K`, hit count, IDs, rank, `Precision@K`, `Recall@K`, `nDCG@K`, latency | Whether the right and complete sources were found |
| Context assembly | Dropped, duplicate, truncated chunks; token estimate; final fact coverage | Whether evidence was lost after retrieval |
| Generation | Answer relevance, groundedness, factual correctness, citation accuracy | Whether the model used the evidence properly |
| Operations | p50/p95 latency, timeouts, retries, token usage, cost/request | Whether a candidate meets SLA/budget |
| Regression | Shifts by question group, corpus/prompt/model/retriever version | Pinpoints which version introduced a quality drop |

Aggregate metrics should not attach verbatim questions, source IDs, or `trace_id` as high-cardinality labels. Use access-controlled logs/traces or a dedicated audit store for provenance; avoid putting secrets, sensitive content, or personal data in span attributes.

### Example: Reading a Report Between Two Versions

| Metric on the Same Test Suite | Version A | Version B | Interpretation |
| --- | ---: | ---: | --- |
| `Recall@5` | 0.80 | 0.93 | B finds more relevant sources |
| `Precision@5` | 0.74 | 0.61 | B includes more results that are not directly useful |
| Final-prompt fact coverage | 0.77 | 0.72 | B may be dropping facts during context assembly |
| Grounded answer rate | 0.85 | 0.79 | B's answers are less supported by final evidence |
| p95 end-to-end latency (seconds) | 2.1 | 3.4 | B is slower |

This is **hypothetical** data. You cannot infer root cause from averages alone: inspect the cases that regressed, document ordering, truncated content, index versions, and related traces. An improvement in recall can coincide with a drop in end-to-end quality.

## 11. Designing a Reproducible Regression Evaluation Workflow

1. **Freeze inputs:** query set, relevance labels, required facts/support sets, corpus snapshot, access permissions, chunk/source mapping rules.
2. **Establish baseline:** run the current configuration, recording rankings, evidence metadata, latency, token counts, and prompt/model versions.
3. **Test the new version:** keep unrelated variables fixed; apply identical metrics, thresholds, and duplicate/unjudged policies.
4. **Analyze by cohort:** inspect single-source, multi-source, exceptions, new documents, and unanswerable questions; avoid relying solely on overall averages.
5. **Inspect final context:** for cases with strong retrieval yet wrong outputs, check which evidence survived into the prompt and compare with the answer.
6. **Review disagreements:** have domain experts adjudicate tricky labels, equivalent sources, negations, version conflicts, or high-risk cases.
7. **Report the decision:** state metric deltas, sample sizes, variance, cost, latency, and remaining known failures; set thresholds based on business needs.

Report both **micro and macro aggregation** when test cases have varying numbers of relevant documents. **Macro** averages scores per question, weighting every question equally; **micro** sums hits and golden relevant documents across the whole set before dividing, giving questions with more relevant IDs greater weight. State the aggregation method clearly to avoid comparing two “average recall” reports computed differently.

Do not treat a few percentage points of difference on a small test set as conclusive. When results involve stochasticity (from a judge or generation), run multiple trials and report distributions, confidence intervals, or appropriate statistical checks before major decisions.

## 12. Practice Exercise

A leave-policy lookup system has three essential documents:

| ID | Evidence |
| --- | --- |
| `P01` | Full-time employees receive **12 annual leave days** per year |
| `P02` | Leave requests of **3 consecutive days or more** must be submitted **5 business days** in advance |
| `P03` | Leave requests are **approved by the direct manager** |
| `P09` | Annual public holiday calendar |
| `P10` | Remote work policy |

Question: “How many leave days are provided, what is the rule for submitting long leave requests, and who approves them?”

The retriever returns `[P01, P09, P03, P10, P02]`. The application sends **only the first three passages** to the model.

**Tasks:**

1. Compute `Precision@3`, `Recall@3`, `Precision@5`, `Recall@5`, and `Hit@5` assuming `R = {P01, P02, P03}`.
2. Assuming each essential document supports exactly one required point: compute fact coverage for top-5 retrieval and for the prompt containing only the first three passages.
3. Give one reason why `P02` might miss the top 3 despite containing critical evidence.
4. Propose one retrieval change and one context-assembly change; state what to measure to verify they work.
5. If the model answers the submission rule wrongly even though `P02` is in the top 5, which layer should you investigate first?

### Suggested Answers

1. In top 3 (`P01, P09, P03`), `P01` and `P03` are relevant: `Precision@3 = 2/3`; `Recall@3 = 2/3`. In top 5, all three sources appear: `Precision@5 = 3/5`; `Recall@5 = 1`; `Hit@5 = 1`.
2. Top-5 retrieval has fact coverage `3/3 = 1`. The prompt holds only `P01, P09, P03`, giving fact coverage `2/3`, **assuming no other transformations occurred**.
3. `P09` shares the “leave/holiday” topic and may rank high via semantic similarity; `P02` contains the condition “3 consecutive days or more,” which can be harder to match if the query is vague or chunking split the condition.
4. Try reranking that prioritizes passages with direct evidence, or widening candidates before reranking; also select passages for **required-fact coverage** rather than raw top 3. Measure `Recall@3`, `Precision@3`, final fact coverage, groundedness, tokens, and latency.
5. First check whether `P02` **actually entered the final prompt**. If not, inspect context selection/truncation; if it entered intact, investigate the prompt, model, and evidence interpretation.

## Key Takeaways

- **Relevance:** does the document contain evidence needed for *the specific question*? Never equate it with merely sharing a topic.
- **Document recall:** how many golden relevant documents were retrieved? **Fact coverage:** how many required facts have sufficient evidence?
- **Read `Precision@K` and `Recall@K` together:** increasing K can raise completeness while adding noise, tokens, cost, and latency.
- **Do not infer prompt quality from retrieval alone:** evaluate final-context coverage after filtering, reranking, compression, and truncation.
- **Score on labeled, versioned test suites:** control for duplicates, incomplete labels, access permissions, expired records, and unanswerable questions.
- **Link evaluation with observability:** use rankings, provenance, traces, metrics, and prompt/model/pipeline versions to pinpoint the exact layer causing regressions.
