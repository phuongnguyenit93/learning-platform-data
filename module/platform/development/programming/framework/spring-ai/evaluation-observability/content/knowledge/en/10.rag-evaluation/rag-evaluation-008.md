# Comparing Top-k, Filtering, and Reranking Changes in RAG

> **Chapter:** RAG Evaluation  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG and tool-calling tests; combining metrics, traces, tokens, cost, and latency to identify why quality changes across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `candidateK`, `rerankK`, `finalK`, and token budgets; describe the impact of changing top-k at **each stage**.
2. Design controlled comparisons between **unfiltered vs. filtered**, **without rerank vs. with rerank**, and different K levels on the same label set.
3. Distinguish **mandatory** filters (access control, tenant, source validity) from **relevance-improving** filters; recognize failures caused by filtering after slicing top-k.
4. Measure `Recall@K`, `Precision@K`, `MRR@K`, `nDCG@K`, final-prompt evidence coverage, grounded answering ability, latency, tokens, and cost.
5. Identify why an experiment increases retrieval recall yet reduces answer quality; make configuration decisions aligned with operational constraints.

## 1. Three Tuning Knobs That Often Interact

In Retrieval-Augmented Generation (RAG), the pipeline fetches a pool of candidate documents, optionally filters by metadata, reorders them via a reranker, selects passages for the prompt, and calls the LLM. Three common types of changes:

- **Top-k:** Increasing/decreasing result count at a stage. Raising retrieval K can surface more evidence; raising prompt K can add noise, tokens, and processing time.
- **Filters:** Allowing only results matching criteria. Proper filters remove out-of-scope data; overly tight filters can drop the very source needed to answer.
- **Reranking:** Rescoring and reordering candidates so more useful passages appear earlier; a reranker **cannot recover a document missing from its input list**.

```mermaid
flowchart TD
    Q["Question + access scope"] --> F["Mandatory filtering at source"]
    F --> RET["Retriever: fetch candidateK"]
    RET --> L["Business metadata filter"]
    L --> RR["Reranker: rescore and select rerankK"]
    RR --> S["Select finalK + token budget"]
    S --> P["Final prompt/messages"]
    P --> M["ChatModel generates answer"]
    RET --> E1["Candidate retrieval metrics"]
    RR --> E2["Post-rerank metrics"]
    P --> E3["Final-context coverage"]
    M --> E4["Groundedness / factual correctness"]
```

This diagram shows **one** way to organize the flow. Some systems apply filters directly inside the vector store query, while others combine search-layer filtering and post-rerank filtering. What is mandatory is **clear observation boundaries** so you know when K is applied and which step dropped each document.

### There Is No Single “topK” Variable Across Every Pipeline

| Symbol | Meaning | Example | Risk When Misunderstood |
| --- | --- | ---: | --- |
| `candidateK` | Candidates fetched from search before rerank | 20 | Setting `topK=20` in vector search while the prompt receives only 4 passages |
| `rerankK` | Results kept after reranking | 8 | Reranker receives 20 inputs yet forwards only 8 |
| `finalK` | Maximum passages selected for context | 4 | Seeing high retrieval recall while the prompt misses a source at rank 5 |
| `contextTokenBudget` | Token limit allocated for evidence | 1,500 | Selecting 4 IDs while some passages get truncated mid-sentence |
| `answerMaxTokens` | Model generation token limit | 300 | Not the count of retrieved documents |

In a sequential pipeline that adds no new sources, typically `finalK ≤ rerankK ≤ candidateK`. If there are multiple retrieval branches, tools, or document expansion, these inequalities may not hold directly. Record figures **per branch and per model call**.

## 2. A Fixed Test Set for Comparison

Hypothetical example: a user asks “How far in advance must a travel request be submitted, who approves it, and what additional approval is needed if expenses exceed the cap?”

| ID | Content | Document Type | Has Required Evidence? |
| --- | --- | --- | --- |
| `D01` | Submit **at least 3 business days** in advance | `policy` | Yes: deadline |
| `D02` | **Department head** approves | `policy` | Yes: approver |
| `D03` | Exceeding the cap needs additional **finance** approval | `appendix` | Yes: expense exception |
| `D07` | Maximum meal allowance is 150,000 VND | `guide` | No |
| `D08` | Hotel booking instructions | `guide` | No |
| `D09` | Expired business travel policy version | `archived` | No for current-policy questions |
| `D10` | Weekly travel schedule for one team | `schedule` | No |
| `D11` | Other internal announcement | `notice` | No |

Assume all sources are authorized unless specific constraints are stated in an experiment. Ground-truth labels at the **source-document level** have `R = {D01, D02, D03}`, and the three required facts are `F1` (deadline), `F2` (approver), and `F3` (extra approval).

For the same query, a hypothetical vector search returns the ranking:

```text
Rank            1     2     3     4     5     6     7     8
Document       D01   D07   D08   D02   D09   D03   D10   D11
Gold relevant   1     0     0     1     0     1     0     0
```

This is an **illustrative dataset**, not figures from Spring AI or a production service. It shows that a retriever can place one accurate source at the top while ranking two supplementary pieces of evidence lower down.

### Experimental Configurations

| Run | `candidateK` | Business Filter | Rerank | `finalK` | Results Entering Context Selection (Hypothetical) |
| --- | ---: | --- | --- | ---: | --- |
| **A — baseline** | 3 | None | No | 3 | `[D01, D07, D08]` |
| **B — larger candidates** | 8 | None | No | 3 | `[D01, D07, D08]` |
| **C — add rerank** | 8 | None | Yes, promotes all three sources first | 3 | `[D01, D02, D03]` |
| **D — overly narrow type filter** | 8 | Only `doc_type=policy` | No | 3 | `[D01, D02]`; drops appendix `D03` |
| **E — properly scoped filter** | 8 | Allow `policy`, `appendix`; exclude expired | No | 3 | `[D01, D02, D03]` |

In D/E, filtering is assumed to run **across all eight candidates before taking finalK** while preserving relative order. In practice, pushing filters down into the search engine can alter both the candidate set and ordering because the search algorithm runs over the filtered corpus; do not treat the table as a behavioral guarantee of any vector store.

Notable point in B: raising `candidateK` from 3 to 8 created the **opportunity** to find all sources, yet taking the raw top three results still leaves the prompt unimproved. It must be paired with an appropriate **selection, filtering, or reranking** step.

## 3. Designing Measurements at the Right K Position

A metric like `Recall@3` is meaningful only when you know **which ranked list** was fed into the formula. Use consistent names:

- `candidate_recall@8`: fraction of gold sources inside the initial eight candidates.
- `post_filter_recall@3`: fraction of gold sources inside the top three results **after filtering**.
- `post_rerank_recall@3`: fraction of gold sources inside the top three results **after reranking**.
- `final_context_fact_coverage`: fraction of facts whose evidence **remains intact in the final prompt**, after selection and token truncation.
- `answer_groundedness`: fraction of answer claims genuinely grounded in the prompt.

With `R = {D01,D02,D03}` and the table from Section 2:

| Run / Stage | Top-3 Results After Stage | `Precision@3` | `Recall@3` | `Hit@3` |
| --- | --- | ---: | ---: | ---: |
| A — candidates | `D01,D07,D08` | `1/3` | `1/3` | `1` |
| B — first 3 candidates | `D01,D07,D08` | `1/3` | `1/3` | `1` |
| C — after rerank | `D01,D02,D03` | `3/3` | `3/3` | `1` |
| D — after `policy` filter | `D01,D02` | `2/3` | `2/3` | `1` |
| E — after `policy+appendix` filter | `D01,D02,D03` | `3/3` | `3/3` | `1` |

By convention here, `Precision@3` always uses denominator **3**, even when run D retains only two results. Keep the denominator convention and duplicate-ID policy fixed when comparing. MRR/Hit equal 1 across all runs because `D01` is always first, yet they fail to detect differences in **capturing all three sources**. That is why recall, coverage, and rank quality must be measured together.

### Candidate Recall Sets the Ceiling for the Reranker

If candidates lack `D02` and `D03`, a reranker cannot promote them to the top. In a pipeline that only reorders existing candidates:

\[
\text{RelevantIDs}(RerankedTopK)\subseteq\text{RelevantIDs}(Candidates)
\]

Hence `Recall(RerankedTopK) ≤ Recall(Candidates)` when measured against the same gold set and ID granularity. With `candidateK=3` in run A, the reranker's maximum recall on those candidates is only `1/3`, even if the reranker is 100% accurate.

If post-rerank recall looks **higher** than logged candidate recall, check whether the two stages used different ID granularities, filtering was logged at the wrong stage, or the pipeline actually performed additional retrieval/expansion between those points.

## 4. Changing Top-k: How Much Increase Is Reasonable?

### 4.1. Increasing Candidates and Increasing Context Are Different Decisions

Keeping `candidateK=20` can give the reranker plenty of options while capping `finalK=4` avoids an overly long prompt. Conversely, raising `finalK` from 4 to 12 can feed more evidence to the model, yet also introduces noisy and duplicate passages into the context.

| Adjustment | Possible Expectation | What to Measure to Conclude |
| --- | --- | --- |
| Increase `candidateK`, hold `finalK` | Candidate recall rises; reranker takes longer | Candidate recall, post-rerank recall, rerank latency |
| Increase `finalK`, hold retrieval | More evidence enters prompt, but noise grows | Final-context fact coverage, groundedness, input tokens |
| Decrease `finalK` | Saves tokens; may lose exceptions or secondary sources | Fact coverage, citation accuracy, cost |
| Increase `rerankK` | Gives downstream steps more sources | Recall at forwarded rank, latency, tokens |
| Decrease `candidateK` | Faster, but caps recall ceiling | Candidate Recall@K, multi-source failure count |

### 4.2. Measure Curves Across K, Do Not Tune on a Single Point

Run `candidateK = 3, 5, 10, 20` with the **same queries, corpus, and filters**. When evaluating reranking, hold `finalK` constant (e.g., 4) to see the impact of expanding candidates. When evaluating context size, hold candidates and rerank fixed, varying only `finalK` or `contextTokenBudget`.

Record per question: candidate IDs, order, source revisions, dropped documents, and token counts of the **final segments**. A `Recall@K` curve normally never decreases as K grows on **a fixed ranking**, but if each K triggers a fresh search using approximate algorithms or different filters, results need not be strict prefixes of one another.

### 4.3. K Cannot Replace a Token Budget

Two chunks of 200 vs. 2,000 tokens carry vastly different costs. `finalK=4` does not guarantee all evidence across those four chunks fits into the prompt. When truncation applies, store the **final context** rather than IDs alone; a source can remain present while losing its exception clause.

For multi-part questions, selecting passages by **fact coverage** may outperform taking the raw top-K chunks; test any such strategy against labels and verify evidence integrity.

## 5. Metadata Filters: Reducing Noise or Dropping Evidence

Filters may use `tenant_id`, `role`, `effective_date`, `document_type`, `language`, `region`, `revision`, or document status. Two categories must be handled differently.

### 5.1. Mandatory Permission and Validity Filtering

Unauthorized sources **must never serve as answer candidates**, even with high relevance scores. Searching the full corpus and applying ACL after taking top 3 can leave top 3 filled with unauthorized items; after filtering, nothing remains even though the authorized corpus had the right doc at rank 4 or lower.

Required practices:

- Enforce tenant/ACL filtering at a **trusted retrieval source** or an equivalent security boundary, never relying on the model to obey instructions.
- When search does not reliably support filtering, use partitioned indexes/scopes per permission; post-hoc quality filtering **never replaces** authorization controls.
- The gold set `R` must reflect **valid documents within the test case's authorized scope**. Do not penalize the retriever's recall for withholding documents the user is forbidden to view.
- Never place titles, content, or secret IDs of denied documents into prompts or general logs.

### 5.2. Quality Filtering: Must Verify False Negatives

For instance, `doc_type=policy` filters out travel guides and allowances, yet also drops `D03` because it is an `appendix`. Overall precision may rise while multi-source recall falls. `doc_type in (policy, appendix)` may fit this example better, though it is not automatically right for every domain.

Common filter failure modes:

1. **Missing/inconsistent metadata:** Some documents lack `doc_type` or use `"policy-appendix"` instead of `"appendix"`.
2. **Wrong effective-date field:** Filtering on `updated_at` instead of `effective_from` drops active versions or keeps expired ones.
3. **Overly rigid locale/language scope:** An English source may be the only authoritative source for a Vietnamese question.
4. **Query-inferred concept filters:** A query classifier mispredicts document type and filters out the needed source.
5. **Filtering after slicing topK:** Returns fewer results even when valid sources sat right after `candidateK`.

Measure **filter survival rate** (fraction of candidates kept), **relevant drop count** (gold sources dropped), `Recall@K` before/after filtering, and rate of cases missing context evidence due to filters.

### 5.3. Order of Filtering and Top-k Changes Results

With ranking `[D01,D07,D08,D02,D09,D03,...]`:

```text
Wrong for finding complete sources:
  search top3            -> [D01,D07,D08]
  filter policy+appendix -> [D01]

Filter across wide-enough candidates (illustrative):
  search top8            -> [D01,D07,D08,D02,D09,D03,D10,D11]
  filter policy+appendix -> [D01,D02,D03]
  take final3            -> [D01,D02,D03]

If the filter is pushed down into the index:
  search within eligible corpus -> list and scores may differ;
  must re-measure on the real system.
```

**Note:** Fetching `top8` then filtering is a **quality** experiment over already-authorized candidates. For ACLs, block access directly at the source or an equivalent security layer; never treat this example as guidance to filter permissions after reading forbidden data.

## 6. Rerankers: Improving Rank Without Creating Evidence

Initial retrievers typically optimize for **finding potentially relevant candidates**. A reranker takes `(question, candidate_text)` and produces updated scores or orderings better aligned with answering the question.

A reranker can be a cross-encoder model, an LLM judge/reranker, a business rule, or a learning-to-rank model. Each brings different latency, cost, and interpretability trade-offs.

| Aspect | Initial Retriever | Reranker |
| --- | --- | --- |
| Input | Query + index/corpus | Query + existing candidate list |
| Goal | Find relevant sources, prioritize recall | Promote useful sources before context selection |
| Can add sources absent from candidates? | Yes, via search | No, if only reordering |
| Risk | Misses keywords, conditions, new docs, bad filters | Favors on-topic passages, demotes secondary evidence |
| Cost | Index/search latency | Scoring many candidates, CPU/GPU or tokens |
| Primary metric | Candidate Recall@K | nDCG@K, MRR@K, post-rerank Recall@finalK, latency |

### 6.1. MRR Is Insufficient for Multi-Source Questions

In the example, `D01` was at rank 1 both before and after reranking. `MRR@3 = 1` in both A and C. Yet A lacked `D02, D03` in the prompt, whereas C placed all three in the top 3. Better evaluation combines `Recall@3`, `Precision@3`, fact coverage, and a rank metric counting all relevant documents such as `nDCG@3`.

### 6.2. Reranking Can Hurt If Its Rubric Is Wrong

If a reranker asks “which sentence looks most like the question?”, it may prioritize the deadline passage and push the **exception** passage to the bottom, even when the exception is mandatory. For multi-source queries, account for evidence diversity, conditions/exceptions, and sub-query branches.

When comparing rerankers:

- Keep **the exact same ordered candidate list and text** in offline experiments when isolating ranking quality.
- Evaluate at the actual downstream `K`, not merely standalone reranker scores.
- Record model/version, score normalization, reranker prompt (if LLM-based), candidate count, batch size, timeout, and cost.
- Check negations, multi-condition clauses, numbers, newly added sources, Vietnamese, and structured documents.

### 6.3. Reranking and Source Authority

A high relevance score does not grant permission to bypass ACLs or pick an expired policy. Rerank only over **valid sources**; currency, access permissions, and authority must be enforced by confirmed rules at the data layer.

## 7. Designing Controlled Experiments

To know whether a change helps, every experiment needs a measurable hypothesis and a fixed baseline.

### 7.1. Lock Baseline Variables

Record at minimum:

- `dataset_version`, `qrels_version`, and labeling level (source/chunk/fact).
- `corpus_version`, `index_version`, ingestion/chunking pipeline, embedding model, and duplicate handling.
- Query settings, query rewrite version, ACL/metadata filters, tenant, effective date.
- `candidateK`, `rerankK`, `finalK`, token budget, prompt/model version.
- Metric configuration, judge/rubric version, and token/cost accounting method.

Changing embeddings, filters, rerankers, prompts, and models simultaneously obscures root causes. Perform **ablation**: add one change at a time to a baseline, then test combinations once individual effects are understood.

### 7.2. Suggested Experiment Matrix

| ID | Hypothesis | Single Change | Primary Metric | Trade-off Condition |
| --- | --- | --- | --- | --- |
| `T1` | Multi-source questions need more candidates | `candidateK: 5 → 20`; hold reranker/finalK | Candidate recall and final Recall@K | Search/rerank latency |
| `T2` | Metadata filtering removes noise | Add verified `doc_type` filter | Post-filter Precision/Recall@K | Relevant drop / ACL correctness |
| `T3` | Reranker surfaces right sources earlier | Enable rerank on same 20 candidates | nDCG@finalK, Recall@finalK | Rerank latency/cost |
| `T4` | Larger context retains all facts | `finalK: 3 → 5`; hold upstream | Final-prompt fact coverage | Tokens, groundedness |
| `T5` | Deduplicating chunks improves efficiency | Add dedup before context selection | Unique source coverage | Were chunks with distinct facts lost? |
| `T6` | Combining filter and rerank works better | Keep filter, enable rerank on same eligible set | End-to-end answer quality | Latency, cost, stability |

A rigorous comparison scores **per case**, then aggregates by cohort. Do not compare only 10 easy sample questions; include multi-source, conditions/exceptions, fresh data, ambiguous queries, Vietnamese, and **unanswerable** questions.

### 7.3. Two Distinct Comparison Modes

**Offline replay:** Freeze candidate lists in an evaluation file and run different filtering/reranking algorithms. This isolates post-search stages, yet does not reflect changes from pushing filters down into the index.

**End-to-end replay:** Re-run the full pipeline with fixed corpus/index/ACL across configurations. This reflects live operations, though results can vary due to approximate search, network, judge models, and generation models.

Never conclude “the filter did not change recall” from offline replay and assume it holds verbatim for a vector-index pushdown filter; where a filter executes can alter the candidate pool.

## 8. Java: Per-Stage Metrics Against the Same Label Set

The Java 17+ helper below accepts a ranked ID list and binary qrels at the **same unit** (all source IDs or all chunk IDs). A repeated ID counts as a hit only on its first occurrence, yet **still consumes a rank position**, reflecting the slot cost of the actual ranking.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class RetrievalStageMetrics {
    private RetrievalStageMetrics() {}

    public record Scores(
            double precisionAtK,
            double recallAtK,
            boolean hitAtK,
            double reciprocalRankAtK) {}

    public static Scores score(
            List<String> rankedIds, Set<String> goldRelevantIds, int k) {
        Objects.requireNonNull(rankedIds, "rankedIds");
        Objects.requireNonNull(goldRelevantIds, "goldRelevantIds");
        if (k < 1 || goldRelevantIds.isEmpty()) {
            throw new IllegalArgumentException(
                    "K must be positive and gold relevant IDs must not be empty");
        }

        Set<String> seen = new HashSet<>();
        int hits = 0;
        double firstRelevantRr = 0.0;

        for (int i = 0; i < Math.min(k, rankedIds.size()); i++) {
            String id = rankedIds.get(i);
            if (seen.add(id) && goldRelevantIds.contains(id)) {
                hits++;
                if (firstRelevantRr == 0.0) {
                    firstRelevantRr = 1.0 / (i + 1);
                }
            }
        }

        return new Scores(
                hits / (double) k,
                hits / (double) goldRelevantIds.size(),
                hits > 0,
                firstRelevantRr);
    }

    public static void main(String[] args) {
        Set<String> gold = Set.of("D01", "D02", "D03");
        List<String> baseline = List.of("D01", "D07", "D08");
        List<String> reranked = List.of("D01", "D02", "D03");

        System.out.println(score(baseline, gold, 3));
        // Scores[precisionAtK=0.333..., recallAtK=0.333...,
        //        hitAtK=true, reciprocalRankAtK=1.0]

        System.out.println(score(reranked, gold, 3));
        // Scores[precisionAtK=1.0, recallAtK=1.0,
        //        hitAtK=true, reciprocalRankAtK=1.0]
    }
}
```

**Example conventions:** `Precision@K` uses denominator K even when fewer than K hits return; qrels are assumed exhaustive; graded relevance is not scored; queries with an empty gold set go to a separate *no-evidence/abstention* test suite. When a source has multiple chunks, normalize IDs consistently and do not count multiple chunks of one source as multiple documents if labels are at source level.

### 8.1. Measuring the Same Run Across Stages

```java
import java.util.List;
import java.util.Set;

Set<String> gold = Set.of("D01", "D02", "D03");
List<String> candidates = List.of(
        "D01", "D07", "D08", "D02",
        "D09", "D03", "D10", "D11");
List<String> afterRerank = List.of(
        "D01", "D02", "D03", "D07",
        "D08", "D09", "D10", "D11");

var candidateMetrics =
        RetrievalStageMetrics.score(candidates, gold, 8);
var finalMetrics =
        RetrievalStageMetrics.score(afterRerank, gold, 3);

// candidateMetrics.recallAtK() = 1.0
// finalMetrics.recallAtK() = 1.0
// In a run without rerank, taking the first 3 candidate IDs yields only 1/3.
```

Do not compare `Precision@8` and `Precision@3` as if they were the same constant-base variable. To measure **the isolated effect of reranking**, compute `Recall@3`/`nDCG@3` **before and after reranking on the same candidates**, using the same label set.

## 9. Spring AI: Where to Fetch Candidates, Apply Filters, and Rerank

In Spring AI, `VectorStore` supports searching `Document`s, and some versions provide `SearchRequest.builder()` with `query(...)` and `topK(...)`. The snippet below illustrates the **retrieval stage** and intentionally avoids assuming every app uses the same advisor or reranker:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

// Example inside a service with a configured VectorStore.
int candidateK = 20;
var request = SearchRequest.builder()
        .query(question)
        .topK(candidateK)
        .build();

List<Document> candidates = vectorStore.similaritySearch(request);

// Record IDs, ranks, source revisions, stage metadata, and search latency.
// Apply quality filtering and reranking per pipeline contract.
// Record post-rerank ordering and final context before ChatModel.
```

This is an **illustrative snippet** for common APIs, not a standalone runnable class; verify against your running Spring AI version. Some `VectorStore`s support `filterExpression` in `SearchRequest` to push metadata filtering into the query, yet **syntax, data types, and filter support** depend on the vector store version and provider. Never copy an unverified filter expression and assume it enforces ACLs properly.

For applications using `ChatClient` and retrieval advisors, the advisor may run search, inject context, or modify the request before calling the model. Therefore:

1. To measure **actual advisor candidates**, instrument retrieval inside the advisor or read the corresponding metadata if supported by your version.
2. To measure **post-rerank**, capture order and content after the actual reranker runs.
3. To measure **final context**, observe the prompt/messages immediately before `ChatModel`, after any advisors that can still modify messages.
4. When using `tool calling`, each tool response can supply evidence for a **subsequent model call**, requiring its own `call_id` and provenance.

Do not treat an isolated `similaritySearch(...)` call as the advisor's exact result if the advisor applies query rewriting, filtering, reranking, or its own token policy.

### Reranker Inside the Application

You can define an internal contract decoupled from the reranker provider:

```java
import java.util.List;
import org.springframework.ai.document.Document;

public interface DocumentReranker {
    // Preserve provenance: IDs and metadata must remain traceable after reranking.
    List<Document> rerank(
            String question, List<Document> authorizedCandidates);
}
```

Implement adapters for cross-encoders or LLM rerankers in the integration layer per your specific library and version. In production, define timeout handling, retries, and fallback to the initial order; record `rerank_status` so requests with successful reranks are not mixed with fallback requests.

## 10. End-to-End Check: Good Retrieval Does Not Guarantee Good Answers

After reranking, `D01,D02,D03` may rank at the top, yet `D03` loses its “additional finance approval” clause due to the token budget. Then:

- `post_rerank_recall@3 = 1` by ID.
- `final_context_fact_coverage = 2/3` if the prompt retains complete evidence only for `F1` and `F2`.
- The model answering “no additional finance approval needed” is **ungrounded** and potentially factually wrong.

To isolate root causes, run two generation calls with the same prompt/model:

1. **Retrieved context:** the context produced by the current pipeline.
2. **Oracle context:** passages verified by reviewers to contain complete `F1,F2,F3`.

If oracle context fixes the answer while retrieved context fails, inspect retrieval, filtering, reranking, and context selection. If both fail, inspect the model/prompt/interpretation, citations, and stability. Results help **narrow down** causes rather than proving causality absolutely, since ordering, context length, and randomness also interact.

### When Top-k Increases Yet Factual Correctness Drops

Causes to examine:

- Added noise leads the model to rely on documents that do not directly answer.
- Outdated or out-of-scope documents entered the context.
- Conditions/negations were truncated to make room for other documents.
- The LLM's attention was diluted across multiple similar passages with different effective rules.
- The prompt did not constrain citations tightly enough, causing the model to blend facts across sources.

Verify these hypotheses using **actual evidence manifests and traces**, rather than concluding from total token counts alone.

## 11. Observing Metrics, Traces, Latency, and Cost

Evaluation answers *“how did quality change?”*; observability helps answer *“within this request, which passages were dropped or took time?”*. Spring AI can integrate with Micrometer Observation/Tracing depending on version and configuration. Specific span/field names below are **illustrative application design examples**, not guaranteed defaults of any Spring AI version.

```text
trace_id = trace-rag-008
  request_id = req-008
    auth_filter        eligible_corpus_version=policy-v3
    vector_search      candidate_k=20, returned=20, latency_ms=86
    metadata_filter    kept=15, removed=5, policy=policy-and-appendix-v2
    rerank             input=15, output=6, latency_ms=122
    context_assembly   final_k=4, blocks=4, truncated=1
    model.call         call_id=req-008-answer-1,
                       input_tokens=1810, output_tokens=196,
                       latency_ms=920
    evaluation         candidate_recall_at_20=1.0,
                       final_fact_coverage=0.67,
                       answer_groundedness=partial
```

| Telemetry Group | What to Record | Meaning |
| --- | --- | --- |
| Retrieval | `candidateK`, candidate count, rank, IDs, corpus/index version, latency | Did raising K actually surface more relevant sources? |
| Filter | Policy name/version, kept/dropped counts, relevant drops in tests | Is the filter too tight or wrongly scoped? |
| Rerank | Model/version, input count, output count, rank deltas, latency, fallback | Does it promote needed sources at acceptable cost? |
| Context | `finalK`, token budget, duplicate/truncated block counts, evidence manifest | Did evidence survive into the final prompt? |
| Generation | Prompt/model version, groundedness, citation support, answer completeness | Did the model use provided evidence accurately? |
| Operations | p50/p95 end-to-end latency, retries, timeouts, tokens, cost/request | Is the quality gain worth the latency and spend? |

A rerank step may lift `Recall@4` while adding 250 ms latency; accepting that trade-off depends on task SLA and risk. API-based reranker cost may be billed per token/call; answer-LLM cost calculations must use actual usage and the pricing sheet/model in effect at execution time.

**Do not put verbatim questions, documents, API keys, or high-cardinality individual IDs into metric labels.** Traces store correlation IDs and references to an access-controlled audit store. When prompt snapshots are needed to verify groundedness, apply encryption, retention limits, and access policies.

### Comparing Multiple Versions

| Metric on the Same Test Suite | Baseline A | Version B | Version C |
| --- | ---: | ---: | ---: |
| Candidate Recall@K | 0.78 | 0.91 | 0.91 |
| Recall@4 after selection/rerank | 0.67 | 0.69 | 0.85 |
| Final-context fact coverage | 0.66 | 0.68 | 0.81 |
| Grounded answer rate | 0.84 | 0.83 | 0.88 |
| p95 latency (seconds) | 1.9 | 2.2 | 2.7 |
| Average input tokens | 1,000 | 1,050 | 1,450 |

This table is **hypothetical**: B raised candidate K with only minor downstream gains; C added reranking/better context selection so coverage rose, trading off latency and tokens. You cannot establish causality if the corpus, prompts, models, or test set also changed between runs.

## 12. Reporting Changes with Reproducible Data

An illustrative per-case record:

```json
{
  "run_id": "rag-exp-008",
  "case_id": "travel-approval-001",
  "trace_id": "trace-example-008",
  "corpus_version": "travel-policy-v3",
  "qrels_version": "travel-qrels-v2",
  "pipeline_version": "hybrid-rerank-v5",
  "prompt_version": "answer-v4",
  "model_version": "model-a",
  "config": {
    "candidate_k": 8,
    "final_k": 3,
    "filter_policy": "policy-and-appendix",
    "reranker": "reranker-v2"
  },
  "ranked_candidates": [
    "D01", "D07", "D08", "D02", "D09", "D03", "D10", "D11"
  ],
  "post_filter_ids": ["D01", "D02", "D03"],
  "post_rerank_ids": ["D01", "D02", "D03"],
  "final_context_ids": ["D01", "D02", "D03"],
  "metrics": {
    "candidate_recall_at_8": 1.0,
    "final_recall_at_3_by_id": 1.0,
    "final_context_fact_coverage": 0.6667,
    "answer_groundedness": "PARTIAL"
  },
  "observability": {
    "retrieval_latency_ms": 83,
    "rerank_latency_ms": 104,
    "model_input_tokens": 1750,
    "model_output_tokens": 160
  }
}
```

The numbers above are **illustrative only**. `final_context_ids` contains `D03`, yet `final_context_fact_coverage` is only `2/3` because the example assumes D03 had its finance-approval sentence truncated. To explain the discrepancy, store **final evidence text or access-controlled fingerprints/snapshots**, not IDs alone.

### Testing Whether Changes Are Real or Sample Noise

For each question, record baseline and candidate scores to compute the **paired difference**. Report per-case/macro averages and cohorts (single-source, multi-source, exceptions, unanswerable). With a sufficiently large test suite, use paired bootstrap by `case_id` to estimate confidence intervals for metric differences.

If generation or the judge is stochastic, run multiple trials or fix parameters where feasible. Avoid claiming a few percentage points of improvement as certain on a 10-question set.

## 13. Pre-Deployment Decision Checklist

1. **Is test scope aligned?** Same questions, corpus, ACLs, effective dates, and labels.
2. **Is K tracked per stage?** Candidate K, rerank K, final K, and token budgets have distinct names.
3. **Do filters respect permissions?** ACLs enforced reliably at the source/security boundary; qrels include only authorized sources.
4. **Were filter false negatives checked?** Check appendices, active revisions, missing metadata, and multi-language cases.
5. **Does the reranker receive enough candidates?** Check the candidate recall ceiling before blaming the reranker.
6. **Do metrics capture evidence completeness?** Do not rely on Hit/MRR alone; report Recall@K, nDCG, and fact coverage.
7. **Was the final prompt observed?** Compare post-compression/post-truncation final evidence against answers and citations.
8. **Are latency and cost tracked?** Compare p50/p95, rerank overhead, tokens, and retries.
9. **Were failure cases tested?** Multi-hop, exceptions, unanswerable queries, stale data, tool errors, and prompt injection.
10. **Can configuration be rolled back?** Version configs so you can revert to baseline if real quality drops.

## 14. Practice Exercise

A leave-policy test case has three relevant documents: `R = {P01, P02, P03}`.

- `P01`: annual leave allowance.
- `P02`: submission rule for long leave requests.
- `P03`: approver.
- `P07`: holiday calendar, does not directly answer.
- `P08`: remote work guide, does not directly answer.

The retriever returns candidates `[P01, P07, P08, P02, P03]`. Two configurations:

| Config | Candidate K | Rerank | Final K | Context by ID |
| --- | ---: | --- | ---: | --- |
| X | 3 | No | 3 | `[P01, P07, P08]` |
| Y | 5 | Yes, promotes needed evidence first | 3 | `[P01, P02, P03]` |

**Tasks:**

1. Compute `Precision@3` and `Recall@3` for X and Y.
2. Why might `Hit@3` or `MRR@3` fail to distinguish the two configurations?
3. If you raise X's candidate K to 5 while still taking the top 3 **without reranking or filtering**, do the final-K metrics change?
4. Suppose `P03` has `doc_type=appendix`. What bug will a filter allowing only `doc_type=policy` cause?
5. If Y's context contains all three IDs yet `P02`'s text truncated off the condition “3 consecutive days or more,” can final-context fact coverage be scored `3/3`?
6. List at least three data items to record in traces/evaluation reports to compare quality and cost between X and Y.

### Suggested Answers

1. X has one right source in three slots: `Precision@3 = 1/3`, `Recall@3 = 1/3`. Y has three right sources: `Precision@3 = 1`, `Recall@3 = 1`.
2. Both place `P01` first; `Hit@3 = 1` and `RR@3 = 1` for both. They do not reflect whether `P02, P03` were retrieved.
3. No. Keeping retrieval order unchanged, the top 3 remain `[P01, P07, P08]`; raising candidates only gives downstream steps more options.
4. `P03` will be dropped despite holding mandatory evidence. Check filter false negatives and allow appendices when valid; for ACLs, continue enforcing separate access checks.
5. No. The ID remained in the prompt, but the sentence proving the fact was truncated; inspect the **final text**. Fact coverage drops to `2/3`.
6. For example: candidate list and ranking, post-filter/post-rerank IDs, final context snapshot/manifest, `candidateK/finalK`, `Recall@K`/fact coverage, rerank latency, input tokens, estimated cost, and corpus/prompt/model versions.

## Key Takeaways

- **Top-k operates across multiple stages:** increasing candidate K does not automatically lift quality if final K and context selection stay unchanged.
- **Filters must match their purpose:** ACL/tenant/validity are source constraints; business filters must be measured for both precision gains and risk of dropping evidence.
- **A reranker cannot invent missing documents:** candidate recall caps post-rerank recall when a pipeline only reorders existing candidates.
- **Compare identical datasets and same-stage metrics:** report Recall/Precision, ranking metrics, final-context coverage, groundedness, citations, latency, tokens, and cost.
- **Draw conclusions from traces and failed questions:** identify whether sources were lost in search, filtering, reranking, or context trimming before changing prompts or models.
