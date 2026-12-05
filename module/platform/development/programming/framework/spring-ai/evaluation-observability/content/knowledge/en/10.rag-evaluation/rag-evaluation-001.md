# Distinguishing Retrieval Quality and Generation Quality in RAG

> **Chapter:** RAG Evaluation  
> **Scope:** Spring AI Evaluation & Observability — evaluating Retrieval-Augmented Generation (RAG) systems and tracking quality across prompt, model, data, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **retrieval quality**, **generation quality**, and **end-to-end quality**.
2. Choose appropriate metrics for each layer, such as `Recall@K`, `Precision@K`, answer relevance, groundedness to evidence, and factual correctness.
3. Design test data to pinpoint whether a failure originates in retrieval, context assembly, the prompt, or the generation model.
4. Correlate evaluation results with metrics, traces, tokens, cost, and latency when operating a Spring AI application.

## 1. Two Quality Layers in a RAG System

RAG typically fetches data from a document repository before asking a language model to compose an answer. An incorrect answer can stem from **failing to find the required evidence** or from **finding the right evidence but using it incorrectly**. If we only score the final answer, it is hard to know which part needs to be fixed.

```mermaid
flowchart LR
    Q["User question"] --> R["Retrieve / filter / rank"]
    R --> D["Retrieved document chunks"]
    D --> C["Context assembly, token budget"]
    C --> G["Prompt + generation model"]
    Q --> G
    G --> A["Answer + citations"]
    D --> E1["Retrieval evaluation"]
    C --> E1
    A --> E2["Generation evaluation"]
    C --> E2
    Q --> E2
```

| Scope | Core Question | Outputs to Observe | Failure Example |
| --- | --- | --- | --- |
| **Retrieval** | Were enough chunks containing relevant evidence retrieved? | Ordered list of `document/chunk ID`s, retrieval scores, selected content | Question requires clause A, but `topK` does not include A |
| **Context assembly** | Was the retrieved evidence actually passed to the model? | Context *after* filtering, reranking, compression, and token truncation | A is in `topK`, but gets truncated from the prompt |
| **Generation** | Did the model answer the question accurately, completely, and based on the provided evidence? | Generated text, source citations, claim-level evaluation | A is in the prompt, but the model reasons incorrectly |
| **End-to-end** | Does the user receive a correct and trustworthy answer within acceptable cost and latency? | Final answer, task outcome, user feedback, latency/cost | Answer is correct, but exceeds the latency budget |

**Note:** Good retrieval supports good generation, but does not guarantee it. Conversely, a model may answer correctly from its parametric knowledge even when the system fails to retrieve the necessary source; such an answer may be **factually correct in content yet ungrounded in the authorized documents**.

### Three Easily Confused Concepts

- **Document relevance:** Whether a retrieved chunk serves the question; used to evaluate retrieval.
- **Answer relevance:** Whether the answer directly addresses what the user asked; used to evaluate generation. A very long but off-topic answer scores low.
- **Faithfulness / groundedness:** Whether the claims in the answer are supported by *the actual context provided to the model*. This differs from factual correctness verified against an independent source.

In the Spring AI Evaluation & Observability module, `relevance` scoring, `fact checking`, and RAG tests should be viewed at their respective layers; observability figures such as tokens and latency help explain fluctuations, but **do not by themselves prove an answer is correct**.

## 2. Preparing Ground-Truth Data for Scoring

You cannot measure retrieval completeness without knowing which documents are truly needed. For each test question, you should define a **golden case** verified by a domain expert in advance.

| Field | Purpose |
| --- | --- |
| `id`, `question` | Stable identifier and test question |
| `relevant_doc_ids` | Set of document or chunk IDs that actually contain the required evidence |
| `required_facts` | Mandatory points that must appear in a correct answer |
| `reference_answer` | Reference answer for checking completeness and domain accuracy |
| `answerable` | Whether sufficient authorized data exists to answer, or whether the system must abstain/ask for clarification |
| `corpus_version` | Document corpus version, enabling reproducible tests |
| `tags` | Scenario groups: multi-step, noisy documents, negation, missing data, version conflicts, etc. |

Hypothetical example of a company business travel policy:

```json
{
  "id": "travel-001",
  "question": "How many days in advance must an employee submit a travel request, and who approves it?",
  "relevant_doc_ids": ["D01", "D02"],
  "required_facts": [
    "Submit at least 3 business days in advance",
    "Department head approves"
  ],
  "reference_answer": "Submit at least 3 business days in advance; approved by the department head.",
  "answerable": true,
  "corpus_version": "travel-policy-v3",
  "tags": ["multi-evidence", "policy"]
}
```

Suppose `D01` states the deadline of **3 business days**, `D02` states the approver is the **department head**, and `D07` only discusses meal allowances. The ground-truth set for this question is `R = {D01, D02}`. This is **illustrative** data, not a real policy.

When the search store splits documents into multiple chunks, you must choose **the same unit of comparison**: `chunk ID` to `chunk ID`, or map chunks back to `source document ID` if ground-truth labels are at the document level. A single document appearing across three near-identical chunks should not be counted as three independent pieces of evidence. Keep the corpus version, chunking strategy, and access permissions fixed during a comparison run.

## 3. Evaluating Retrieval Quality

Suppose retrieval returns an ordered list `L = [d1, d2, ..., dK]`, and `R` is the labeled set of relevant documents. Common metrics:

| Metric | Meaning | Formula / Interpretation | When to Use |
| --- | --- | --- | --- |
| **Hit@K** | Is there *at least one* relevant document in the top K results? | `1` if `L[:K] ∩ R` is non-empty; otherwise `0` | Questions that only require finding a single piece of evidence |
| **Precision@K** | How many positions in the top K results are relevant? | `number of relevant documents in top K / K` | When you want to reduce noise and context tokens |
| **Recall@K** | Out of all required evidence, how much was retrieved? | Number of relevant documents in top K divided by the size of set `R` | Questions that require synthesizing multiple sources |
| **MRR@K** | How high up does the first relevant document appear? | Average `1 / rank` of the first relevant document; `0` if none | When you want evidence to appear early |
| **nDCG@K** | Ranking quality when documents have graded relevance levels | Discounted gain by rank, normalized by the ideal ordering | When graded relevance labels are available |

With the example above, retrieval returns `[D01, D07, D02]` for `K = 3`:

- `Hit@3 = 1` because at least one relevant document was found.
- `Precision@3 = 2/3 ≈ 0.67` because two out of three positions contain necessary evidence.
- `Recall@3 = 2/2 = 1.00` because both `D01` and `D02` were found.
- The reciprocal rank of the query is `1/1 = 1` because the first relevant evidence is at position 1.

A query with `Hit@3 = 1` can still have low `Recall@3`: finding `D01` while missing `D02` leaves the model without data on the approver. Therefore, **do not use Hit@K in place of Recall@K** for questions requiring multiple pieces of evidence.

These metrics should be computed across **many questions** and then averaged or analyzed by group. If `R` is empty (the question cannot be answered from the corpus), `Recall@K` is not defined in the usual way; evaluate the ability to detect *missing evidence* separately and avoid mechanically assigning a 100% score.

Beyond ID labels, you should also score **content relevance of the context**: does the chunk actually contain the needed statement, did OCR/chunking errors strip an important condition, or was an outdated version retrieved? High vector similarity scores do not automatically mean the evidence is right.

### Evaluating Before and After Context Assembly

A pipeline may apply query rewriting, hybrid vector/keyword search, a reranker, metadata filtering, and then context compression. When diagnosing issues, store two lists:

1. **Candidates:** documents found by retrieval before reranking, filtering, or truncation.
2. **Actual sent context:** the chunks and content versions present in the final prompt.

If `D02` is in candidates but missing from the context, the fault lies in **reranking, filtering, compression, or the token budget**—you cannot yet conclude that vector search failed.

## 4. Evaluating Generation Quality

Score generation using **the question + the context the model actually received + the generated answer**, and add a reference answer or independent verification source when needed. You can use human reviewers, deterministic rules, or an LLM-as-a-judge with a clear rubric.

| Criterion | Question When Scoring | Failure Signs |
| --- | --- | --- |
| **Answer relevance** | Does it address the exact issue and scope the user asked about? | Includes lots of topic-related info without giving the needed conclusion |
| **Groundedness / faithfulness** | Is every key claim supported by the *provided* context? | Fabricates approvers, numbers, or conditions absent from the context |
| **Factual correctness** | Is the content accurate compared to the reference answer/trusted source? | Uses an outdated rule and outputs factually wrong information |
| **Completeness** | Are all mandatory points included to resolve the question? | Gets the deadline right but omits the approver |
| **Citation accuracy** | Does the cited source actually support the statement attached to it? | Attaches `[D07]` to a deadline claim when D07 only covers meal allowances |
| **Abstention / uncertainty** | Does it state there is insufficient data when claims cannot be verified? | Guesses even when no evidence was found |
| **Format / safety constraints** | Does it obey output structure and task constraints? | Returns invalid JSON schema or leaks restricted information |

Distinguish two questions that are often conflated:

- **“Is it grounded in the context?”** evaluates groundedness. If a source document is outdated and wrong, yet the model copies it faithfully, the answer can still be *grounded*.
- **“Is it true to reality / current policy?”** evaluates factual correctness. This requires an independent reference or a version-controlled corpus.

For example, the context says “submit **3 business days** in advance,” but the answer says “**2 days**.” Retrieval may achieve `Recall@3 = 1`, while both groundedness and factual correctness of the answer are poor. Conversely, if the context only contains `D02` yet the model still guesses “3 days” from external knowledge, the answer looks right but **is not backed by evidence provided in the context**.

### Rubric for Human Reviewers or LLM-as-a-Judge

For a given answer, you can score separately on three levels:

- `0` — **Incorrect / ungrounded:** ignores the question, fabricates material facts, or contradicts the evidence.
- `1` — **Partial:** gets some points right, but misses important conditions or includes unsupported claims.
- `2` — **Pass:** answers all mandatory points accurately, adds no unsupported claims, and has matching citations.

Do not immediately collapse all dimensions into a single “quality score.” Record **which claim was wrong, which evidence chunk was used, and the scoring rationale** so issues can be fixed. When using LLM-as-a-judge, pin the rubric and judge version, check agreement with human reviewers on a sample set, and inspect disagreements. A judge can also exhibit bias and return different scores across runs.

## 5. One Question, Four Outcome Types

Continuing with `D01` (3 business days), `D02` (department head), and `D07` (meal allowance):

| Scenario | Actual Context Sent to Model | Answer | Diagnosis |
| --- | --- | --- | --- |
| **A** | `D01, D07, D02` | “Submit **2 days** in advance, approved by **HR**.” | **Retrieval sufficient**, **generation wrong**: model ignored or misinterpreted sources |
| **B** | `D07, D02` | “Submit **3 business days** in advance, approved by the department head.” | **Retrieval missed D01**; the “3 days” figure is **ungrounded** even though it matches the reference answer |
| **C** | `D01, D07, D02` | “Submit **at least 3 business days in advance [D01]**; **approved by the department head [D02]**.” | Both retrieval and generation meet the example requirements |
| **D** | Candidates had `D01, D02`; final prompt only kept `D01` | “Submit 3 days in advance; approver unknown.” | Search found the right docs; **context assembly** dropped `D02` |

Action recommendation matrix:

| Retrieval / Context | Generation | Priority Investigation Area |
| --- | --- | --- |
| Sufficient evidence | Correct, grounded | Monitor stability, latency, and cost |
| Sufficient evidence | Wrong or incomplete | Prompt, model, decoding, source interpretation, citation |
| Missing evidence | Wrong or must abstain | Chunking, embedding, query rewrite, hybrid search, reranker, filter, `topK` |
| Missing evidence | Answer looks right | Check groundedness and risk of the model injecting out-of-corpus knowledge |

Do not blame the model solely because the output is wrong, and do not increase `topK` indefinitely: too many noisy chunks can raise cost, increase latency, and degrade answer accuracy.

## 6. Isolating Faults with Controlled Experiments

### Experiment A — Evaluate Retrieval Alone

Run the same question set across retrieval configurations **without calling the generation LLM yet**. Compare `Recall@K`, `Precision@K`, `MRR@K`, and the rate at which the actual sent context retains sufficient evidence. Keep the corpus and labeling fixed; record the chunking, embedding, index, filter, reranker, and `K` versions.

If retrieval improves while the final answer does not, inspect context assembly and generation next. Avoid assuming that a higher retrieval score will raise generation scores proportionally.

### Experiment B — Fix Context, Vary Only Generation

Supply **the exact same context set** to two prompt or model versions, with the same rubric and questions. Compare completeness, groundedness, factual correctness, citation accuracy, and abstention rate, while logging tokens and latency. If stability matters, run multiple iterations because model outputs can vary.

### Experiment C — Oracle Context to Separate Root Causes

For each question, run generation twice using the same prompt/model version:

1. **Retrieved context:** the chunks actually supplied by the current system.
2. **Oracle context:** the chunks verified to contain complete evidence (`D01 + D02`).

If generation fails with retrieved context but succeeds with oracle context, the system likely has an issue **fetching or preparing evidence**. If both fail, focus on **the generation layer's reading and reasoning over evidence**. This is a *fault-isolation* technique, not absolute causal proof; ordering, context length, and stochasticity can also play a role.

### Experiment D — Unanswerable Questions

Include questions whose answers **do not exist in the document corpus**, for example, “Does this policy apply to a branch not mentioned in the docs?”. The system passes when it recognizes the lack of evidence and asks for more details or declines to conclude as required by business rules. This is an important test class because a fluent answer does not equate to reliability.

## 7. Integrating into a Spring AI Application

A Spring AI application typically uses a `VectorStore` to search for `Document` objects, then passes context into a `ChatClient` call or through an advisor in the pipeline. To measure retrieval independently, capture the list of IDs, order, content, and metadata of retrieved chunks **before** evaluating the answer.

The Java snippet below illustrates deterministic measurement on a known labeled set:

```java
import java.util.List;
import java.util.Set;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public final class RetrievalEvaluationExample {
    private RetrievalEvaluationExample() {}

    public record RetrievalScores(double precisionAtK, double recallAtK) {}

    public static RetrievalScores scoreRetrieval(
            Set<String> relevantIds, List<String> rankedIds, int k) {
        if (k <= 0 || relevantIds.isEmpty()) {
            throw new IllegalArgumentException(
                    "K must be positive and a labeled relevant document set must be provided");
        }

        long matched = rankedIds.stream()
                .limit(k)
                .distinct()
                .filter(relevantIds::contains)
                .count();

        return new RetrievalScores(
                matched / (double) k,
                matched / (double) relevantIds.size());
    }

    public static RetrievalScores evaluate(
            VectorStore vectorStore, String question,
            Set<String> relevantIds, int k) {
        List<Document> hits = vectorStore.similaritySearch(
                SearchRequest.builder().query(question).topK(k).build());
        List<String> rankedIds = hits.stream()
                .map(Document::getId)
                .toList();
        return scoreRetrieval(relevantIds, rankedIds, k);
    }
}

// How to call in a test with a configured VectorStore:
// RetrievalEvaluationExample.evaluate(
//     vectorStore, "Who approves a travel request?", Set.of("D01", "D02"), 3);
```

**Conditions for this example to produce valid results:** `Document.getId()` must correspond to the labeled ID scheme; in real systems, you often need to store a stable `source_id`/`chunk_id` in metadata and map to the right scoring level. The sample code assumes Java 17+ and a compatible Spring AI `SearchRequest.builder()` API. If fewer than K documents are returned, the `Precision@K` formula above still uses K as the denominator, treating missing slots as not found; this convention should be explicitly documented.

For generation, collect `question`, **actual sent context**, `answer`, and `citation IDs`, then score them using a rubric. Spring AI provides evaluator concepts such as `RelevancyEvaluator` and `FactCheckingEvaluator` in supported versions; verify the API of the version in use and how context is passed. **Do not treat RelevancyEvaluator results as Recall@K:** scoring whether an answer is relevant to a question cannot replace comparing retrieved document IDs against `relevant_doc_ids`.

An evaluation result record structure might look like:

```json
{
  "case_id": "travel-001",
  "run_id": "eval-2026-11-27-01",
  "corpus_version": "travel-policy-v3",
  "retrieval_config": "hybrid-k3-rerank-v2",
  "prompt_version": "answer-v4",
  "model_version": "model-a",
  "retrieved_ids": ["D01", "D07", "D02"],
  "context_ids": ["D01", "D02"],
  "precision_at_3": 0.667,
  "recall_at_3": 1.0,
  "answer_relevance": 2,
  "groundedness": 2,
  "completeness": 2,
  "judge_notes": "Includes both required points and appropriate citations"
}
```

In this dataset, the `0–2` scores are a **custom rubric for the example**, not a mandatory scale from Spring AI or any specific evaluator.

### If the Pipeline Uses Tool Calling

For RAG systems combined with tools, add checks for:

- Was the tool called **only when needed**, with appropriate parameters and within authorized permissions?
- Was the tool output used accurately, or did the model ignore/misinterpret it?
- Did the model speculate about tool output when the tool errored, timed out, or returned empty data?

This is likewise the boundary between **selecting the right data source** and **using the output from that source properly**. Store the tool name, sanitized parameters, status, latency, and returned evidence for root-cause analysis.

## 8. Combining Evaluation with Observability

**Evaluation** answers “is the system performing well, and where does it fail on the test suite?”. **Observability** shows “what did the running version do at each step?” via metrics, traces, and logs. Both should be linked via `run_id`, `case_id`, and `trace_id` whenever possible.

| Layer | Data to Track | Questions Answered |
| --- | --- | --- |
| Retrieval | Normalized query, `topK`, document count returned, IDs, rank, similarity scores, index/corpus version, latency | Did search, filtering, or evidence ordering change? |
| Context assembly | IDs before/after rerank, context tokens, dropped/truncated chunks, prompt version | Was evidence lost even though retrieval found it? |
| Generation | Model/prompt version, input/output tokens, latency, timeout, retries, citation IDs | Which model is slower or uses more tokens? |
| Evaluation | Retrieval and generation scores by `case_id`, failure category, judge/rubric version | Which layer concentrates failures, and from which version did they start? |
| End-to-end | Task success rate, p50/p95 latency, cost/request, appropriate abstention rate | Is the quality gain worth the added cost and latency? |

Micrometer Observation/Tracing and corresponding Spring AI observability integrations can help capture timings, tokens, and pipeline spans depending on version and configuration. Specific metric or span names may vary across versions; when implementing, inspect the **actual** measured telemetry and avoid assuming every call carries full usage/cost fields. Cost is typically **estimated** from token counts and the pricing table for the applicable model and effective date.

Example of reading results after a pipeline change:

| Metric on the Same Test Suite | Version A | Version B | Notes |
| --- | ---: | ---: | --- |
| `Recall@5` | 0.82 | 0.92 | Retrieves more ground-truth evidence |
| Groundedness scoring rubric `2` | 0.88 | 0.76 | Answers are actually less faithful to sources |
| p95 latency (seconds) | 2.1 | 3.4 | Slower on long-request groups |
| Average input tokens | 1,200 | 2,300 | Context may have bloated |

The numbers above are purely **hypothetical**. They suggest inspecting the prompt/context in version B and checking for noise introduced by extra documents; you cannot assert the root cause from four aggregate numbers alone.

**Operational rule:** Never log secrets, personal data, API keys, or sensitive content indiscriminately into traces. Use IDs, sanitized metadata, controlled sampling, and access controls when viewing source text is necessary.

## 9. Designing a Regression Evaluation Workflow

A minimal workflow to evaluate before changing prompts, models, chunking, or retrieval:

1. **Freeze the test suite and corpus:** Separate test data from examples used for tuning. Include single-source, multi-source, noisy, unanswerable, version-conflict, and varied-phrasing questions.
2. **Run retrieval independently:** Save `topK` and actual sent context; compute metrics per question group, especially `Recall@K` for multi-source cases.
3. **Run generation under controlled conditions:** Same questions and rubric; measure relevance, groundedness, correctness, completeness, and citation accuracy; reserve hard cases for human review.
4. **Diagnose failure cases:** Compare retrieved context against oracle context, trace where evidence was lost, and cross-reference prompt/model/index versions.
5. **Compare baseline and candidate:** Inspect layer-by-layer deltas, error distributions, p50/p95 latency, and tokens/cost. Do not claim improvement based on a handful of nice examples.
6. **Set thresholds by business requirements:** For instance, a policy advisory task requires higher groundedness and citation accuracy than a brainstorming task. Thresholds must reflect real test sets and acceptable risk levels—there is no universal number.

Overall averages can mask critical failure cohorts: a system may achieve high `Recall@5` yet fail on multi-source questions or recently updated documents. With small test suites, differences of a few percentage points may be noise; report sample counts, per-group results, and variance, and consider reruns or appropriate significance checks before deciding.

### Checklist When a RAG Answer Is Wrong

1. **Does the evidence exist in the currently accessible corpus?** If not, fix the data or abstention behavior.
2. **Did the retriever find the right `document/chunk`?** If not, inspect query, chunking, embedding, hybrid search, filters, reranking, and `K`.
3. **Did the evidence survive to the final prompt?** If not, inspect token limits, compression, formatting, and context ordering.
4. **Did the model read the evidence accurately, cover all points, and cite correctly?** If not, inspect the prompt, model, answer constraints, and verification strategy.
5. **Can it be reproduced via traces and versions?** If not, add observability telemetry before guessing.

## 10. Self-Check Exercise

With `R = {D01, D02}`, run `K = 3`. Given two systems:

| System | Top 3 | Answer |
| --- | --- | --- |
| X | `[D01, D07, D02]` | “Submit 2 days in advance, approved by HR.” |
| Y | `[D07, D02, D09]` | “Submit at least 3 business days in advance; approved by the department head.” |

**Tasks:**

1. Compute `Precision@3` and `Recall@3` for X and Y.
2. Explain why Y's answer cannot be considered fully grounded.
3. Propose an experiment to determine whether X's problem lies in generation or context assembly.

### Suggested Answers

- **X:** `Precision@3 = 2/3`, `Recall@3 = 2/2 = 1`. Retrieval found both sources; the answer got both the deadline and approver wrong, so inspect the actual sent context and generation.
- **Y:** `Precision@3 = 1/3`, `Recall@3 = 1/2`. `D01` is missing, so even though the answer matches the reference answer, the claim “3 business days” has no evidence in the context.
- **Experiment:** Compare X's actual context against `D01, D02`; run the same model/prompt once with the actual context and once with the oracle context. If both have full evidence and still fail, focus on generation; if the actual context truncated a source, focus on context assembly.

## Key Takeaways

- **Retrieval quality:** *Was the right and complete evidence found?* Measured on retrieved documents/chunks, typically using `Recall@K`, `Precision@K`, and rank metrics.
- **Generation quality:** *Does the answer address the question, stay factually accurate, cover all required points, and stay faithful to the provided sources?* Measured on the generated answer using a rubric and reference answers/contexts.
- **End-to-end quality:** *Does the overall experience meet quality, latency, and cost expectations?* Measured across both task outcomes and operational telemetry.
- **To fix the right bug:** record outputs at every pipeline boundary, compare retrieved context with oracle context, and link evaluation with versioned metrics/traces.
