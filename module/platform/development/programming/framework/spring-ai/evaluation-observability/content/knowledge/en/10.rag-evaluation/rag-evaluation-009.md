# Isolating Failures Across Data, Retrieval, Prompt, or Generation in RAG

> **Chapter:** RAG Evaluation  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality using test datasets, relevance, fact checking, and RAG or tool-calling tests; while measuring metrics, traces, tokens, cost, and latency to pinpoint root causes of quality regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Partition a RAG pipeline into observable boundaries to identify **at which step evidence vanished or was misinterpreted**.
2. Recognize symptoms of **source data**, **retrieval/ranking**, **prompt/context assembly**, and **generation** failures, alongside tool/measurement errors easily mistaken for those four categories.
3. Design controlled experiments using **oracle source**, **oracle context**, **fixed prompt**, **fixed context**, and **fixed model** to test hypotheses rather than guessing.
4. Collect golden datasets, evidence provenance, metrics, traces, tokens/latency/cost, relevance scores, groundedness, and factual correctness for regression analysis.
5. Write a **failure-hypothesis** classifier in Java and apply it to a Spring AI flow without mistaking a document ID for proof that the model received full content.

## 1. A Wrong Answer Can Originate in Many Places

In Retrieval-Augmented Generation (RAG), a question does not go straight to the model. A simple path may include: selecting the corpus, splitting documents into chunks, generating embeddings/index, retrieving candidates, filtering permissions and versions, reranking, assembling context into the prompt, calling `ChatModel`, parsing the answer, and rendering citations.

Suppose a user asks: **“How far in advance must a travel request be submitted, who approves it, and when is additional finance approval needed?”**. The application replies: “Submit 2 days ahead; HR approves; no finance approval needed.” There are at least four possibilities:

- **Wrong or missing data:** The corpus holds only an outdated policy, lacks a document specifying the approver, or contains unexcluded drafts.
- **Wrong retrieval:** The corpus holds the authoritative source, yet the retriever fails to find it or ranks it outside the selected range.
- **Wrong prompt / context:** The retriever found the right source, yet filtering/reranking/truncation dropped the exception, or the prompt fails to distinguish active sources from expired versions.
- **Wrong generation:** The model received complete sources and clear instructions, yet reasoned wrongly, blended two sources, or generated citations that do not support the claims.

Sometimes there are also **system failures** (timeouts, tool returning errors, stale index) or **measurement errors** (golden labels misaligned with the corpus, judge version changes, missing logs). These issues must be separated rather than blaming everything on “LLM hallucination.”

```mermaid
flowchart TD
    Q["Question + permissions + timestamp"] --> DATA["Corpus/ingestion/index"]
    DATA --> RET["Retrieval candidates"]
    RET --> FILTER["Filter / rerank / selection"]
    FILTER --> PROMPT["Final prompt / messages"]
    PROMPT --> MODEL["ChatModel / tools / generation"]
    MODEL --> ANS["Answer + citations"]
    DATA --> L1["Data evidence"]
    RET --> L2["Candidate ranking and recall"]
    PROMPT --> L3["Final context manifest"]
    ANS --> L4["Claims, correctness, groundedness"]
    L1 --> DIAG["Compare with golden case"]
    L2 --> DIAG
    L3 --> DIAG
    L4 --> DIAG
    DIAG --> TEST["Single-factor experiment"]
```

**Diagnostic principle:** A low score only tells you **there is a symptom**. Determining the **root cause** requires evidence across multiple boundaries and controlled single-change experiments.

## 2. Four Failure Layers and Observable Signals

| Layer | Example Root Causes | Observable Signals | Confirmation Test |
| --- | --- | --- | --- |
| **Source data** | Missing policy, expired source, chunk lost negation, parser dropped table | No valid evidence in authorized corpus/index, or indexed text differs from original | Inspect raw source, revision, chunking/index, ACL, and oracle source |
| **Retrieval / ranking** | Query rewrite drifted, embedding missed terms, `topK` too small, filter too strict, reranker pushed source down | Gold source exists yet absent from candidates or downstream top K | Run retrieval directly against fixed corpus; inspect per-stage ranking and Recall@K |
| **Prompt / context** | Template omitted source, wrong markers, token trimming cut exception, vague system instruction, misleading ordering | Candidates had source yet final text lacked it; or text existed without citation rules | Capture messages at model boundary; rerun with oracle context or prompt variants |
| **Generation / model** | Arithmetic error, wrong multi-hop synthesis, mixed units, fabricated citations, disobeyed clear prompt | Final context is complete and valid, yet answer has unsupported claims or misses required facts | Hold context and prompt fixed; repeat generation / swap model / score claim-level |

### Where Do Context Assembly Errors Belong?

For fine-grained analysis, split “prompt” into two parts:

1. **Context assembly:** Filtering, deduplication, compression, truncation, attaching markers, and assembling evidence into messages.
2. **Instruction design:** System/user templates, answering rules, abstention behavior, source precedence, and citation requirements.

Both shape the model input, yet require different fixes. If a sentence was lost due to a token limit, adding “read carefully” to the prompt will not restore the missing sentence. If evidence is complete yet the prompt allows outside knowledge, revise instructions and retest generation.

### Watch Out for Multiple Simultaneous Causes

The corpus may lack a new source, the retriever may also misfilter appendices, and the model may simultaneously cite wrongly. Fixing retrieval and seeing answers improve **does not prove** every other layer is healthy. Reports should record **primary suspected stage**, **contributing factors**, and **unresolved hypotheses**.

## 3. Golden Cases for Diagnosis, Not Just Scoring

A test suite can store questions and expected answers; diagnosis also requires **provenance** and **mandatory facts**.

**Hypothetical** business travel policy example:

| Source | Evidence | Revision |
| --- | --- | --- |
| `D01` | Must submit **at least 3 business days** ahead, except in confirmed emergencies | `policy-v3` |
| `D02` | **Department head** approves requests | `policy-v3` |
| `D03` | **Exceeding expense cap** requires additional finance approval | `appendix-v3` |
| `D07` | Meal allowance policy | `guide-v3` |
| `D08` | Old policy requiring 5 business days ahead | `policy-v2`, expired |

Golden facts:

- `F1`: Normally submit at least **3 business days** in advance.
- `F2`: **Department head** approves.
- `F3`: When over cap, **finance** provides additional approval.
- `F4`: An **exception** applies for confirmed emergencies.

A structured evaluation case:

```json
{
  "case_id": "travel-approval-001",
  "question": "How far ahead to submit travel, who approves, when is extra approval needed?",
  "query_time": "2026-11-27",
  "access_scope": "employee-demo",
  "answerable": true,
  "corpus_version": "travel-policy-v3",
  "index_version": "travel-index-v6",
  "golden_relevant_source_ids": ["D01", "D02", "D03"],
  "required_facts": [
    {"id": "F1", "support_sets": [["D01"]]},
    {"id": "F2", "support_sets": [["D02"]]},
    {"id": "F3", "support_sets": [["D03"]]},
    {"id": "F4", "support_sets": [["D01"]]}
  ],
  "expected_answer_properties": {
    "use_current_revision": true,
    "cite_factual_claims": true,
    "preserve_conditions_and_exceptions": true
  },
  "tags": ["multi-source", "conditional", "policy"]
}
```

`support_sets` describes sets of sources capable of proving a fact: IDs within one set must all be present, while different sets are alternatives. In practice, verify the **actual evidence passage text**, not merely ID presence. A source can be truncated right on the sentence needed to prove the fact.

### What Else Should Ground-Truth Data Capture?

- **Raw source:** document origin, version, effective date, applicability subject, checksum, and access permissions.
- **Indexed version:** chunk ID, source ID, offset/section, revision, post-parse text, embedding/index version.
- **Retrieval labels:** relevant source IDs or chunk IDs, graded relevance where available, policies for alternative sources and unjudged documents.
- **Answer labels:** required facts, golden claims, conditions/exceptions, whether the question is answerable.
- **Per-run observations:** ranked candidates, post-filter/post-rerank results, **final prompt**, and actual answer.

If qrels were built against v2 while the corpus moved to v3, evaluation scores can report “wrong” for a correct answer. Always check **label/version drift** before blaming the pipeline.

## 4. Leaving Traces at Key Boundaries

### 4.1. Data and Index

Record `corpus_version`, `source_revision`, `chunking_version`, `index_version`, ingestion timestamp, and `chunk_id → source_id` mapping. When a parser drops a table column or strips the word “not,” vector search can still return a valid chunk ID with corrupted content.

A data test should compare:

1. Authoritative original source.
2. Text after extraction/cleanup.
3. Chunks ingested into the index.
4. Context snapshot actually received by the model.

If text degrades at step 2, the fault is **ingestion/data quality**; if step 2 is clean yet chunk 3 loses an essential condition from splitting, the fault is **chunking/index preparation**; if the right chunk sits in the index yet search misses it, the fault is **retrieval**.

### 4.2. Retriever and Reranker

Log ordered lists after each stage: `retrieval_candidates`, `post_filter`, `post_rerank`. Store counts, IDs, ranks, scores if the scale is defined, filter policies, and tool statuses. A `similarityScore=0.9` **is not** a 90% probability of content accuracy.

**Do not label a list “Recall@K”** without reliable gold labels. When qrels exist, align source/chunk granularity and ACL scope, never defaulting unjudged documents to irrelevant.

### 4.3. Final Context and Prompt

This is the boundary separating **accurate retrieval** from **whether the model actually received the data**. The manifest should include:

| Field | Why It Matters |
| --- | --- |
| `request_id`, `trace_id`, `call_id` | Separates multiple model calls within one request |
| `prompt_version`, `model_version` | Controlled prompt/model comparison |
| `final_context_blocks` | Actual evidence inserted after filtering/compression/truncation |
| `marker → source_id/chunk_id/revision` | Verifies citations and applicability scope |
| `final_block_digest`, `truncated`, `position` | Detects altered, truncated, or reordered content |
| `recording_boundary` | States explicitly whether recorded at `ChatModel` input or adapter payload |

**Avoid** logging only `Document.getId()` from `VectorStore` and assuming the full `Document.getText()` reached the prompt: advisors may filter or truncate afterward. If exact text inspection is needed for groundedness scoring, maintain protected snapshots or a reliable mechanism to reconstruct final segments.

### 4.4. Generation and Evaluation Results

Decompose answers into **atomic claims**. Record a status per claim:

- `SUPPORTED`: supported by the final context.
- `CONTRADICTED`: final context contains information opposing the claim.
- `NOT_ENOUGH_INFO`: insufficient basis in the final context.
- `PARTIALLY_SUPPORTED`: misses a condition/exception or one clause.
- `UNJUDGED`: missing snapshot/metadata, judge failure, or not yet reviewed.

Score **factual correctness** against time-appropriate authoritative sources separately from **groundedness**. A model can follow an old policy—grounded yet outdated; or guess reality accurately—factually right yet ungrounded in the prompt. For citations, verify both valid marker targets **and** that the cited passage actually proves the claim.

## 5. Step-by-Step Diagnostic Example

For the business travel question, observe a hypothetical run:

```text
gold:              D01, D02, D03
corpus v3:         has complete D01, D02, D03
retrieval top 6:   D01, D07, D02, D08, D03, D10
post-rerank top 3: D01, D02, D03
selected context:  D01, D02, D03
final prompt:      D01(full), D02(full), D03(truncated)
answer:            "Submit 3 days ahead [1];
                    HR approves [2];
                    no extra finance approval needed [3]."
```

Inspect step by step:

| Question | Reference Data | Tentative Conclusion |
| --- | --- | --- |
| Does the corpus hold current sources? | `D01/D02/D03@v3` | No data gap observed |
| Did the retriever find all gold sources? | `Recall@6 = 3/3` | Retrieval candidates meet source requirements |
| Did the reranker promote sources into top 3? | `[D01,D02,D03]` | Downstream ranking contains all IDs |
| Did the model receive full **text** proving all 3 facts? | `D03` was truncated | Sign of a **context assembly bug** |
| Is “HR approves” supported by `D02`? | `D02` says “department head” | **Generation or instruction error** |
| Is “no finance approval needed” grounded? | Remaining `D03` text lacked the condition | **Ungrounded in the final prompt** |

Do not simply report “retrieval failed,” since `D03` was found. Nor claim “all the model's fault,” since a critical portion was truncated before the model call. This is a case of **multiple layers contributing to failure**.

### False Signals That Cause Misdiagnosis

- Counting `retrieved_count=3` and assuming `context_coverage=100%` without checking post-trimming text.
- Labeling “HR approves” a “hallucination” without checking whether the source document was outdated.
- Concluding the prompt is weak because the model failed to comply when a **tool call failed** and returned no evidence.
- Comparing baseline and release using outputs from a different judge version, creating score shifts due to the **ruler** rather than the pipeline.

## 6. Fault-Isolation Decision Tree

Instead of guessing root causes straight from the answer, follow this sequence:

```mermaid
flowchart TD
    START["Answer wrong / incomplete / ungrounded"] --> I{"Are logs, gold set, and versions reliable?"}
    I -->|No| OBS["Fix instrumentation or labels"]
    I -->|Yes| D{"Does valid, authorized source exist?"}
    D -->|No| DATA["Data/corpus/ACL issue or unanswerable case"]
    D -->|Yes| R{"Do candidates contain evidence?"}
    R -->|No| RET["Retriever, filter, query rewrite, index"]
    R -->|Yes| P{"Does final prompt contain complete text?"}
    P -->|No| ASM["Context selection, truncation, template"]
    P -->|Yes| O{"Is the answer correct and grounded?"}
    O -->|Yes| OTHER["Check rendering, citations, evaluator"]
    O -->|No| GEN["Test fixed prompt, fixed/swapped model"]
```

This is a **triage tree**, not an absolute causal model. An “eligible” source blocked by a misconfigured ACL is a config/authorization bug; a genuinely unanswerable question may expect abstention rather than being a data bug. Keep distinct statuses for `SOURCE_ERROR`, `ACCESS_DENIED`, and `UNANSWERABLE`.

### Three Mandatory Questions Before Editing Code

1. **Where did the evidence first disappear?** In the corpus, candidates, post-filter, or final prompt?
2. **If verified evidence is supplied while keeping the same model/prompt, does the error persist?**
3. **If verified evidence and model are held fixed while changing prompt instructions, does the error drop?**

These three questions turn “RAG gave a wrong answer” into testable hypotheses instead of changing the whole pipeline at once.

## 7. Counterfactual Experiments to Confirm Hypotheses

The goal is changing **one component** while keeping everything else as identical as possible. Suggested matrix:

| Run | Data / Context | Prompt | Model | What Is Being Tested |
| --- | --- | --- | --- | --- |
| **A — baseline** | Context produced by live pipeline | `P0` | `M0` | Actual symptom |
| **B — oracle context** | Gold passages verified by experts | `P0` | `M0` | Does supplying accurate, complete sources fix generation? |
| **C — prompt variant** | **Same oracle context B** | `P1` | `M0` | Isolated effect of instructions/formatting/citations |
| **D — model variant** | **Same oracle context B** | `P0` | `M1` | Isolated effect of model |
| **E — retrieval change** | Context from new retriever | `P0` | `M0` | Combined effect of retrieval + downstream context assembly |
| **F — fixed-context replay** | Same final context snapshot as A | `P0` | `M0` | Generation / provider variance |

**Oracle context** consists of passages verified by domain experts as sufficient to answer, with proper version/permissions. It does not mean dumping the entire corpus; stuffing too many gold documents can also overwhelm the model and make comparisons unfair.

### Interpreting Common Outcomes

| Observed Outcome | Strengthened Hypothesis | Still Needs Verification |
| --- | --- | --- |
| A fails, B succeeds | Retrieval or context assembly lost/corrupted evidence | In A, was the gold source in candidates or truncated? |
| B fails, C succeeds | Prompt/instructions/format had significant impact | Did `P1` inadvertently alter other variables? |
| B fails, D succeeds | Model capability on the task differs | Same tokenizer, truncation, system constraints, and formatting? |
| A and F give unstable results | Generation variance or unpinned dependencies | Sampling, external tools, provider/model drift |
| A succeeds but citations fail | Citation rendering/mapping or citation instructions | Do markers still map to the right source revisions? |
| All runs fail the same fact | Gold/source may be wrong or task exceeds capability | Verify labels, authoritative source, conditions, expected answer |

**Never infer causality from a single run** when models and tools are non-deterministic. For critical cases, run multiple trials and report success rates plus latency/cost distributions; pin seeds and sampling settings when APIs allow, without assuming complete determinism.

### Beware of Unfair Comparisons

- If `M1` has a different context window from `M0`, the same “list of source IDs” does not guarantee the same **text** reached the model.
- If a prompt change alters context ordering or token counts, gains may come from **different inputs**, not just wording.
- If the corpus or ACLs changed between A and E, it cannot count as a retriever-only experiment.
- If the judge sees the oracle answer and favors that phrasing, results can suffer from **data leakage**. Use holdout cases and independent rubrics.

## 8. What to Measure at Each Layer to Avoid Fixing the Wrong Place

| Layer | Metrics or Checks | Data Source | Interpretation |
| --- | --- | --- | --- |
| Data | `source_freshness`, parse loss, revision mismatch, chunk coverage | Raw docs and index | Are right and complete sources available before search? |
| Retrieval | `Recall@K`, `Precision@K`, `MRR@K`, `nDCG@K`, filter drops | Qrels and ranking | Were the right sources found and ranked early enough? |
| Context | `final_prompt_fact_coverage`, `truncated_count`, citation map accuracy | Final messages and gold facts | Did evidence remain intact in the model request? |
| Generation | Grounded claim rate, factual correctness, answer completeness, citation support | Answer, final context, gold sources | Did the model generate accurately and stay grounded? |
| Operations | p50/p95 latency, tool errors, retries, timeouts, tokens, cost/request | Traces/spans, usage | Were failures caused by latency, blocked sources, or cost? |
| Evaluator | `unjudged_rate`, judge disagreement, qrels version drift | Rubric and audit | Are metrics trustworthy enough to draw conclusions? |

### Unanswerable Data

With `R = ∅`, `Recall@K` has denominator 0 and is undefined under standard formulas. Evaluate **abstention correctness** and resistance to unsupported claims. If the retriever returns many topical documents lacking real evidence, never treat high hit counts as success.

### Multi-Source Queries

A question may require `D01` and `D02` together, or another document `D09` containing both. When measuring fact-level coverage, declare **AND/OR** support sets. Document-level `Recall@K` does not fully substitute for having all facts, especially if a chunk was split mid-sentence.

### When Retrieval Looks Stable Yet Factual Correctness Is Low

Quick checks:

1. Does the corpus contain stale/conflicting sources while the gold set expects only the active version?
2. Did context selection prioritize a wrong version despite high candidate recall?
3. Did the model drop conditions like “at least,” “business days,” or “except emergencies”?
4. Was groundedness scored properly against the **final prompt**, or did the judge use **retrieved candidates** as reference?

## 9. Java 17: A Failure-Hypothesis Triage Helper Built from Evidence

The Spring-AI-independent Java class below takes states **already verified by tests/telemetry** and produces a **priority suspect stage**. Each output narrows the investigation rather than proving a single exclusive cause.

```java
import java.util.List;
import java.util.Objects;

public final class RagFailureTriage {
    private RagFailureTriage() {}

    public enum Stage {
        OBSERVABILITY_OR_LABELS,
        SOURCE_DATA,
        RETRIEVAL_OR_RANKING,
        PROMPT_OR_CONTEXT_ASSEMBLY,
        PROMPT_OR_GENERATION,
        NO_DETECTED_FAILURE
    }

    public record Signals(
            boolean referenceValidated,
            boolean retrievalSucceeded,
            boolean authoritativeEvidenceExists,
            boolean retrievedCandidatesContainEvidence,
            boolean finalPromptContainsSufficientEvidence,
            boolean answerMatchesGold,
            boolean answerGroundedInFinalPrompt) {}

    public record Diagnosis(
            Stage firstStageToInvestigate,
            List<String> reasons,
            boolean multipleProblemsPossible) {}

    public static Diagnosis diagnose(Signals s) {
        Objects.requireNonNull(s, "signals");

        if (!s.referenceValidated()) {
            return new Diagnosis(
                    Stage.OBSERVABILITY_OR_LABELS,
                    List.of("Qrels, source revisions, logs, or rubric "
                            + "are unvalidated; cannot blame the pipeline yet"),
                    true);
        }
        if (!s.retrievalSucceeded()) {
            return new Diagnosis(
                    Stage.RETRIEVAL_OR_RANKING,
                    List.of("Retrieval tool failed; inspect timeouts, "
                            + "ACL, index, and network before scoring recall"),
                    true);
        }
        if (!s.authoritativeEvidenceExists()) {
            return new Diagnosis(
                    Stage.SOURCE_DATA,
                    List.of("No authoritative evidence found in authorized "
                            + "corpus: verify ingestion and data scope",
                            "If the case is labeled unanswerable, "
                            + "evaluate abstention behavior instead of treating as failure"),
                    true);
        }
        if (!s.retrievedCandidatesContainEvidence()) {
            return new Diagnosis(
                    Stage.RETRIEVAL_OR_RANKING,
                    List.of("Authoritative source exists but is absent from candidates",
                            "Check query rewrite, index, "
                            + "metadata filters, and candidateK"),
                    true);
        }
        if (!s.finalPromptContainsSufficientEvidence()) {
            return new Diagnosis(
                    Stage.PROMPT_OR_CONTEXT_ASSEMBLY,
                    List.of("Candidates had evidence, final prompt lacked it",
                            "Check rerank, dedup, compression, "
                            + "token trimming, and advisors/templates"),
                    true);
        }
        if (!s.answerMatchesGold()
                || !s.answerGroundedInFinalPrompt()) {
            return new Diagnosis(
                    Stage.PROMPT_OR_GENERATION,
                    List.of("Final context was sufficient yet answer is wrong/ungrounded",
                            "Test prompt variants and model variants "
                            + "on the same oracle context"),
                    true);
        }
        return new Diagnosis(
                Stage.NO_DETECTED_FAILURE,
                List.of("No failure detected from provided signals; "
                        + "still verify citations, output rendering, "
                        + "and unlabeled facts"),
                false);
    }
}
```

### Example Output

```java
var signals = new RagFailureTriage.Signals(
        true,  // golden labels/trace validated
        true,  // retrieval succeeded
        true,  // corpus contains authoritative source
        true,  // candidates contain authoritative source
        false, // final prompt missed a mandatory fact
        false, // answer did not match full gold
        false  // some claims were ungrounded
);

var diagnosis = RagFailureTriage.diagnose(signals);
System.out.println(diagnosis.firstStageToInvestigate());
// PROMPT_OR_CONTEXT_ASSEMBLY
```

**Limitations:** Booleans do not populate themselves. `authoritativeEvidenceExists` requires verifying the corpus and ACLs; `retrievedCandidatesContainEvidence` requires qrels; `finalPromptContainsSufficientEvidence` requires matching the **final text** against facts, not just IDs; `answerMatchesGold` and `answerGroundedInFinalPrompt` require rubrics/gold sources. Triage prioritizes where **evidence was first lost**, without ruling out concurrent generation issues.

A retrieval failure may reflect an **unavailable system** rather than ranking quality; in production, separate `retrievalStatus` into `SUCCESS/EMPTY/ERROR/ACCESS_DENIED` to report exact causes instead of a single boolean.

## 10. Spring AI: Where to Instrument and How to Reproduce

Applications may use `VectorStore`, `ChatClient`, advisors (such as an advisor injecting vector-store data), or tools. There is no single perfect log point for every Spring AI version, so identify the **contract of the running pipeline**.

### 10.1. Example: Calling the Retriever and Recording Candidates

In Spring AI versions with `VectorStore` and `SearchRequest.builder()`:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

// Illustrative snippet inside a service with a configured VectorStore:
String question = "Who approves travel requests and what is the deadline?";
List<Document> candidates = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query(question)
                .topK(8)
                .build());

// Here this only proves retrieval returned those candidate Documents.
// Log IDs, ranks, revisions, and chunk->source mappings at this layer.
// Do not infer those documents entered the outgoing prompt.
```

Depending on version and vector store, metadata filters can accompany `SearchRequest`. For safety, enforce tenant/ACL controls at a trusted security layer without waiting for the LLM. If retrieval lives inside an advisor, an external standalone search call may not reflect the advisor's query rewrite/filter/rerank: instrument **the actual advisor used in live requests**.

### 10.2. Replaying with Fixed Context and Prompt

An isolated generation test should pass the exact verified context through `Prompt` and compare the response:

```java
import java.util.List;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

// Illustrative snippet inside a method with ChatModel and test fixtures.
String system = "Answer only using evidence in the context. "
        + "If evidence is missing, state insufficient basis. "
        + "Cite [1], [2] when stating facts.";

String frozenContext = """
        [1] Travel requests must be submitted at least 3 business days ahead.
        [2] The department head approves requests.
        """;
String question = "How far ahead to submit and who approves?";
String user = "Context:\n" + frozenContext
        + "\nQuestion:\n" + question;

Prompt prompt = new Prompt(List.of(
        new SystemMessage(system), new UserMessage(user)));
String answer = chatModel.call(prompt)
        .getResult().getOutput().getText();

// Save answer, prompt_version, model_id, usage, and latency if available.
// Score groundedness strictly against frozenContext and the test rubric.
```

This example calls **`ChatModel` directly without advisors** to isolate generation behavior. Verify APIs/constructors against your project's Spring AI version. When replaying through `ChatClient` with advisors/memory, messages can still be transformed, so verify the actual prompt passed to the model. To compare answers on identical context, do not let an advisor run retrieval a second time during the experiment.

### 10.3. Essential Instrumentation Points

| Point | Data Recorded | Used To |
| --- | --- | --- |
| Ingestion/index | Raw doc, revision, chunk mapping, index version | Diagnose data quality |
| Search callback | Final query, filters, candidates, scores/rank, latency | Diagnose retrieval |
| Reranker/selector | Input/output IDs, drop reasons, positions | Diagnose rerank/selection |
| `ChatModel` input | Ordered messages, final evidence, prompt digest | Diagnose context assembly |
| Model response | Answer, usage, model status, tool calls | Diagnose generation and operations |
| Evaluator | Claim-level groundedness, correctness, citation links, judge version | Diagnose quality |

Spring AI offers observability integrations depending on version and configuration, yet a default span **does not necessarily** include full candidate IDs or prompt text. Add deliberate instrumentation or manifest references in a separate audit store; advisor names and context accessors can change across versions.

## 11. Diagnosing Tool Calling and Multi-Turn Model Calls

In an agent, the execution trace might look like:

```text
call-1  model decides to call searchPolicies
tool-1  searchPolicies returns D01, D02
call-2  model receives tool message, requests fetchPolicyRevision
tool-2  fetchPolicyRevision returns D03@v3
call-3  model receives D01, D02, D03 -> generates final answer
```

Do not merge evidence across the entire request and attribute it to every call. `D03` **could not** have been available to the model in `call-1` if it only appeared after `tool-2`. Each `call_id` needs its own final manifest.

Tool failure modes to separate:

- **Tool-selection error:** Model chooses the wrong tool or omits a required tool.
- **Tool-argument error:** Right tool chosen, but wrong key, tenant, date, or query passed.
- **Tool execution failure:** Timeout, auth failure, empty data, or malformed payload.
- **Tool output processing error:** Tool returned valid data, yet normalization/sorting/truncation dropped a critical field.
- **Generation error:** Model received accurate tool results yet misinterpreted or miscited them.

A single empty tool response does not prove the corpus lacks sources. When a tool fails, never score retrieval recall by counting all hits as zero; record `retrieval_status`, retries/attempts, and evaluate reliability separately.

## 12. Combining Metrics, Traces, Cost, and Latency

Micrometer Observation/Tracing can be integrated in Spring AI depending on configuration. Span and field names below are **illustrative designs**, not names guaranteed across all Spring AI versions.

```text
trace_id = tr-rag-009
request_id = req-009
  corpus.resolve         corpus_v=policy-v3, index_v=idx-6
  retrieval.search       candidate_k=8, candidates=6, latency_ms=71
  retrieval.rerank       input=6, output=3, latency_ms=114
  context.assemble       blocks=3, truncated_blocks=1
  model.answer           call_id=req-009-answer-1
    manifest_ref         audit://manifest/req-009-answer-1
    input_tokens         1420
    output_tokens        170
    model_latency_ms     930
  evaluation             retrieval_recall_at_6=1.0,
                         final_fact_coverage=0.75,
                         grounded_claim_rate=0.50
```

Useful telemetry for investigations:

| Group | Example Metrics | Diagnostic Meaning |
| --- | --- | --- |
| Data | `index_lag`, parse failures, stale revision rate | Is fresh data reaching the index properly? |
| Retrieval | `Recall@K`, rank deltas, empty rate, filtered count | Are right sources found, and where are they dropped? |
| Context | `final_fact_coverage`, truncated count, context token estimate | Did the prompt retain sufficient evidence? |
| Generation | Groundedness, factual correctness, citation accuracy | Is the answer wrong despite having sources? |
| Reliability | Tool error/timeout/retry rate, response errors | Are there infrastructure or tool issues? |
| Cost/latency | p50/p95 latency, input/output tokens, cost per answered case | Quality vs. operational cost trade-offs |
| Evaluation | `unjudged_rate`, judge disagreement, label version | Are measurement errors or missing labels present? |

### Do Not Blame the Prompt Automatically When Cost Rises

For example, rising p95 latency may stem from a reranker processing 40 candidates instead of 10, slower networking, or longer model outputs. Inspect **per-stage latency** and model/tool call counts, not just total duration. Cost can also rise from retries or paid judges/rerankers even when the final answer is short.

### Securing Observability Data

Never place raw prompts, sensitive questions, internal document content, API keys, or user IDs into metric labels. Traces typically retain only `trace_id`, `call_id`, versions, counts, digests, and `manifest_ref` pointers; detailed evidence snapshots, when authorized, belong in an access-controlled, encrypted audit store with appropriate retention. Short-text hashes can be dictionary-attacked; consider HMAC or risk-appropriate protections.

## 13. Comparing Regressions Across Versions

On the same fixed test set, three versions yield **illustrative** results:

| Metric | A — baseline | B — new retriever | C — new retriever + revised prompt |
| --- | ---: | ---: | ---: |
| `Retrieval Recall@5` | 0.81 | 0.92 | 0.92 |
| `Final-prompt fact coverage` | 0.75 | 0.71 | 0.83 |
| `Grounded answer rate` | 0.86 | 0.80 | 0.90 |
| `Citation support precision` | 0.88 | 0.76 | 0.91 |
| p95 latency (seconds) | 2.0 | 2.5 | 2.7 |
| Average input tokens | 1,100 | 1,650 | 1,700 |

Read reports carefully:

- B retrieved more sources than A, yet prompt fact coverage **dropped**: suspect noisy sources, token truncation, or suboptimal context selection.
- C kept B's retriever yet changed the prompt, and fact coverage **rose**: if only instruction wording changed while context assembly stayed identical, investigate immediately because **prompt coverage is an input property**. Version C may actually have altered the template, context selection, or measurement logic—not merely generation instructions.
- C shows higher groundedness than B, yet causality is unproven if formatting, token budget, and inserted source counts all changed together.

**Lesson:** When an upstream metric shifts during what was supposedly a “model/prompt-instruction-only change,” audit every changed component and instrumentation path. Never let a pretty chart hide contradictions between metric definitions and experiment configs.

### Recommended Regression Workflow

1. **Lock the test suite:** questions, qrels, required facts, corpus snapshot, access permissions, and effective date.
2. **Lock formulas:** K, chunk/source granularity, duplicate handling, unlabeled docs, groundedness scoring, judge/rubric versions.
3. **Record every stage:** candidate ranking, filter/rerank, final prompt evidence, model outputs, and tool attempts.
4. **Run ablations:** vary one factor; when multiple factors must change, document the full experiment matrix.
5. **Compare per case:** find which questions changed outcomes, inspect logs, and identify where evidence was first altered or lost.
6. **Confirm via experiments:** run oracle context, frozen prompt/context, and model variants.
7. **Report counts and uncertainty:** macro metrics per case, error cohorts, unjudged rate, and repeat runs on high-variance cases.
8. **Set business-aligned release gates:** quality, latency, cost, access controls, and acceptable risk.

## 14. Production Incident Triage Checklist

| Question | Evidence to Inspect |
| --- | --- |
| Is the gold answer valid for the caller's date and permissions? | Gold revision, `as_of`, tenant, source authority |
| Did retrieval succeed or did a tool time out? | `retrieval_status`, latency, attempts, errors |
| Does the authoritative document exist in the index? | Ingestion/index version, source-chunk mapping |
| Was it in candidates before filtering? | Search ranking, `candidateK`, query rewrite |
| Was it filtered/reranked out of top K? | Filter policy, kept/dropped IDs, rank deltas |
| Did the fact-proving text survive into final messages? | Prompt manifest, digest, truncated passages |
| Did the prompt specify missing-source/conflict/citation rules? | `prompt_version`, test instructions |
| On which claim did the answer fail? | Claim-level groundedness, correctness, and citation support |
| Was there prompt/model/judge version drift? | Config snapshot, provider/model ID, rubric |
| Which experiment proves a fix resolves the bug? | Oracle-context/frozen-context A/B, replay, and holdout |

Before editing the prompt to “prevent hallucinations,” trace **the path of the evidence**. If a clause never entered the context, you cannot ask the model to cite it accurately; if the context was complete yet the model still erred, test prompt/generation rather than merely raising `topK`.

## 15. Practice Exercise: Identifying Which Layer Lost Evidence

Given a hypothetical corpus with gold sources `D01` (3-business-day deadline), `D02` (department head approves), and `D03` (over-cap expenses require additional finance approval).

The evaluation team records four scenarios:

| Case | Corpus / Index | Retrieval | Final Prompt | Answer |
| --- | --- | --- | --- | --- |
| **A** | Index has only D01 and D02; D03 missing due to parser bug | Finds only D01, D02 | Only D01, D02 | Omits finance approval |
| **B** | Has all three sources | Top 3: D01, D07, D08; D02, D03 outside K | Only D01, D07, D08 | Says HR approves |
| **C** | Has all three sources | Top 5 includes D01, D02, D03 | D03 truncated, losing extra-approval part | Says no finance approval needed |
| **D** | Has all three sources | Top 3 has D01, D02, D03 | Full gold text and prompt requires sticking to sources | Answers “2 days, HR approves” |

**Tasks:**

1. Propose **the first layer to inspect** for each case; state one verification datum and one trial fix.
2. Why should case C not be reported as “retrieval failed” even though the answer lacks evidence?
3. For case D, what experiment separates prompt instruction issues from model generation capability?
4. If case A still outputs accurate finance approval info using the model's pretrained knowledge, does it pass groundedness against the current context?
5. List at least three log fields that prevent false conclusions caused by source version changes or different model calls.

### Suggested Answers

1. **A — data/ingestion:** compare raw D03 vs. indexed chunks, fix parser, and reindex; **B — retrieval/ranking:** inspect `Recall@K` and ranks of D02/D03, try raising candidates with reranking; **C — context assembly:** inspect truncated D03 text in the manifest, tune budget/evidence selection; **D — prompt/generation:** compare claims against gold context, replay the same context with prompt variants and a different model.
2. D03 **was found**; the fact was lost **after** retrieval. Evaluate final-context fact coverage and investigate token trimming/selection.
3. Keep the same oracle context and same model while varying prompt instructions `P0/P1`; then hold prompt and context fixed while testing models `M0/M1`. Repeat runs to avoid mistaking sampling noise for real differences.
4. **No.** A claim can be coincidentally true yet unsupported by context, failing groundedness under a rubric requiring provided evidence.
5. For example: `corpus_version`, `source_revision`, `index_version`, `call_id`, `trace_id`, `prompt_version`, `model_version`, `final_context_digest`, and `retrieval_status`.

## Key Takeaways

- **Diagnose by boundaries:** source data → candidates → filter/rerank → final prompt → answer; never blame every error on the model.
- **Where evidence first disappears** is a key signal, though multiple layers can fail together.
- **Evaluate the right target:** `Recall@K` uses rankings + gold set; groundedness uses **final context**; factual correctness uses version- and time-matched authoritative sources.
- **Controlled experiments:** oracle context, frozen prompt/context, prompt variants, model variants, and ablation verify hypotheses instead of guessing.
- **Link evaluation with observability:** traces, versions, evidence manifests, retries, latency, tokens, and cost separate data, retrieval, prompt, generation, and measurement failures.
