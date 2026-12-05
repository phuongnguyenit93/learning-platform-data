# Evaluating Grounded Answers and Citation Correctness in RAG

> **Chapter:** RAG Evaluation  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — practicing quality evaluation of Spring AI applications through datasets, relevance, fact checking, RAG, and tool calling; combining metrics, traces, tokens, cost, and latency to isolate root causes of regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **context-grounded answers (groundedness/faithfulness)**, **factual correctness**, and **citation correctness**.
2. Decompose an answer into **verifiable claims**, check supporting evidence for each claim, and detect statements that go beyond the scope of the sources.
3. Design datasets containing questions, final context supplied to the model, golden claims, citation markers, sources, and document versions.
4. Build rubrics and metrics such as **grounded claim rate**, **citation validity**, **citation support precision**, **citation coverage**, and **completeness**, with clearly defined denominators and unjudged states.
5. Organize scoring using deterministic rules, LLM-as-a-judge, and human reviewers; integrate into a Spring AI pipeline and use observability to isolate failures.

## 1. Why Does RAG Need Evaluation of Both Groundedness and Citations?

RAG (Retrieval-Augmented Generation) supplies external documents to a language model before generating an answer. A model can **answer correctly while citing the wrong source**, **cite the right source while misinterpreting it**, or **state a plausible-sounding conclusion unsupported by the documents**.

If you only measure retriever `Recall@K`, you know relevant sources *were found*, not whether the answer used them properly. If you only measure answer relevance, you know the answer addresses the question, not whether each statement has evidence.

```mermaid
flowchart LR
    Q["Question"] --> R["Retrieval / rerank"]
    R --> D["Retrieved sources"]
    D --> C["Context after filter, truncation, assembly"]
    C --> G["ChatModel generates answer"]
    G --> A["Answer + citation markers"]
    A --> CL["Extract claims"]
    C --> J["Claim-evidence verifier"]
    CL --> J
    A --> J
    J --> OUT["Groundedness + citation correctness"]
    OUT --> T["Evaluation results + trace"]
```

The core principle is verifying against the **actual context passed into the model call**, after advisors, rerankers, templates, compression, or token trimming have run. A document ID in retrieval logs does not prove that document's content remained in the prompt.

## 2. Distinguishing Quality Criteria

| Criterion | Question to Answer | Reference Data | Failure Example |
| --- | --- | --- | --- |
| **Groundedness / faithfulness** | Is every claim in the answer supported by evidence **provided to the model**? | Prompt/tool message content at that exact model call | Prompt states 3 days, model says 2 days |
| **Factual correctness** | Does the claim match reality or the currently effective policy? | Golden answer, independent authoritative source, effective date | Prompt used outdated 5-day policy, so model answers 5 instead of current 3 days |
| **Answer relevance** | Does the answer actually address the question asked? | Question + answer | User asks who approves; model only explains allowances |
| **Completeness** | Are all mandatory points, conditions, and exceptions included? | Required facts / gold claims set | Deadline is right, but approver is omitted |
| **Citation validity** | Does the marker or link point to a valid source present in the citable evidence set? | Marker → source table, citation schema | Cites `[7]` when the prompt only has `[1]`, `[2]` |
| **Citation support / attribution** | Does the cited source **actually prove** the statement attached to it? | Claim + exact cited passage in final context | Cites meal allowance doc for “department head approves” |
| **Citation coverage** | Do claims requiring attribution carry **sufficient supporting citations**? | Claims + citation-requirement rubric | Multiple factual sentences, but only the first sentence has a citation |

**Groundedness differs from factual correctness:** An outdated document saying “5 days” and a model answering “5 days” can be **grounded** in that old document, yet **factually wrong under current policy**. Conversely, a model answering “3 days” that happens to be true despite having no basis in the prompt can be **factually correct yet ungrounded**.

**Citation validity differs from citation support:** The existence of marker `[D01]` only proves the link has a target; you must read D01's passage to confirm it supports **the exact claim being cited**. A syntactically valid citation can still be a wrong citation.

## 3. Running Example: Answer and Evidence

Suppose a system looks up a company's **hypothetical business travel policy**. The corpus at evaluation time consists of:

| Source | Evidence Passage Placed into Final Prompt | Role |
| --- | --- | --- |
| `D01@v3` — marker `[1]` | “Travel requests must be submitted **at least 3 business days in advance**, except in confirmed emergencies.” | Deadline and exception |
| `D02@v3` — marker `[2]` | “The **department head** approves travel requests.” | Approver |
| `D03@v3` — marker `[3]` | “When **expenses exceed the cap**, **additional finance approval** is required.” | Additional approval |
| `D07@v3` — marker `[4]` | “Maximum meal allowance is 150,000 VND per day.” | Same topic, does not support the three questions |

User asks: **“How far in advance must a travel request be submitted, who approves it, and when is additional approval needed?”**

A grounded answer with proper citations:

> “Normally, requests must be submitted **at least 3 business days** in advance; an exception applies for confirmed emergencies **[1]**. The **department head** approves requests **[2]**. When expenses exceed the cap, additional approval from **finance [3]** is required.”

The following variants illustrate **different failure modes**:

| Answer | Assessment |
| --- | --- |
| “Submit **2 business days** in advance [1].” | Marker exists, but claim **contradicts** `[1]` |
| “**HR** approves [2].” | Marker exists, claim is not supported by `[2]` |
| “Submit 3 business days in advance [4].” | Content may be true, but **source [4] does not prove the deadline** |
| “Submit 3 business days in advance [8].” | `[8]` does not exist in evidence: **citation validity fail** |
| “Submit 3 business days in advance; department head approves.” | Content is right, but **missing citations** if policy mandates attribution |
| “All requests must be submitted 3 business days in advance [1].” | Statement is **over-absolutized**: `[1]` contains an emergency exception |
| “Submit 3 days in advance [1], department head approves [2], and HR sends a confirmation email.” | First two claims supported; last claim **has no evidence** |

One crucial detail: source `[1]` contains the condition **“business days”** and the emergency exception. If the model drops “business” or replaces “normally” with “always,” inspect whether the meaning changed within the business domain. Never conclude solely by keyword matching.

## 4. Decomposing Answers into Verifiable Claims

Grading an entire long paragraph with a single “pass/fail” label is hard to explain when some parts are right and others are wrong. Decompose answers into **atomic claims**: each claim expresses a single proposition verifiable against evidence.

Example:

> “Requests must be submitted at least 3 business days in advance and approved by the department head; requests exceeding the cap also require finance approval.”

This can be decomposed into:

- `C1`: “Standard deadline: at least 3 business days in advance.”
- `C2`: “The department head approves travel requests.”
- `C3`: “If expenses exceed the cap, additional finance approval is required.”

If the answer also says “there are no exceptions,” extract `C4` and evaluate it separately. **Negations, conditions, quantities, subjects, time windows, and policy versions** are integral parts of a claim and must not be stripped during decomposition.

### Claim Decomposition Rules

1. **Preserve meaning:** Keep “at least,” “business days,” “only when,” “except when,” “effective as of ...”. Dropping a condition can turn a true claim into a false one.
2. **Do not accept claims distorted by decomposition bugs:** Claim extraction itself must be spot-checked separately on a human-reviewed sample.
3. **Separate factual statements from framing prose:** “Here is the information” needs no citation; “Users must...” is a claim and requires verification.
4. **Preserve text-position mapping:** Store `claim_id`, source sentence/offset, and citation markers attached to the claim. In multi-clause sentences, a citation at the end of the sentence does not automatically prove every clause.
5. **Allow multi-source claims:** A claim may require combining two documents; mark it supported only when **all pieces of evidence are present**.

### Claim Evaluation States

| Status | Meaning | Example |
| --- | --- | --- |
| `SUPPORTED` | Final evidence actually proves the proposition within the question's scope | “3 business days” is present in `[1]` |
| `CONTRADICTED` | Evidence contains information opposing the proposition | Model writes 2 days when source states 3 |
| `NOT_ENOUGH_INFO` | Insufficient evidence to confirm or refute | Model mentions “requires HR email” when sources never mention it |
| `PARTIALLY_SUPPORTED` | Only part of the claim is proven, or a critical condition is omitted | Says “submit 3 days in advance” while omitting “business” |
| `UNJUDGED` | Missing labels, no access to evidence, or judge cannot decide | Lost prompt snapshot, source document unavailable for inspection |

Do not merge `NOT_ENOUGH_INFO` with `CONTRADICTED`. Both fail groundedness, yet point to different remedies: missing evidence calls for better retrieval/data or abstention, whereas contradiction calls for investigating misinterpretation or version mismatch.

## 5. Citations Must Be Verified at the **Claim–Evidence** Level

Every marker in the answer must point to the **exact passage** the model was allowed to cite; for a 50-page document, pointing to the top-level document title is insufficient for verifying detailed claims.

### 5.1. Structural Citation Checks

First, run deterministic rules:

- Does the marker match the required syntax, e.g., `[1]`, `[2]`, or a valid document URI?
- Does the marker exist in the **final evidence catalog** of that exact model call?
- Does the marker map to the right `source_id`, `chunk_id`, `revision`, and prompt position?
- Does the link or anchor refer to an authorized document/passage? Did its revision change after evaluation time?
- If the task requires citing **page/section**, is location metadata present and consistent?

Structural checks are straightforward, automatable, and more reliable than a language judge.

### 5.2. Checking That the Source **Actually Proves the Claim**

Even when a marker is valid, examine the **semantic and inferential relationship**:

- **Direct support:** A sentence in the evidence directly confirms the claim.
- **Compositional support:** The claim requires combining multiple sources or a valid, clearly explained reasoning chain.
- **Insufficient support:** The source merely shares the topic, or lacks a condition, negation, or scope.
- **Contradictory evidence:** The cited source refutes the claim.

For example, the claim “Expense X is reimbursable with a receipt” may require both:

- `D10`: “Expense X falls under reimbursable expenses.”
- `D11`: “Expenses are reimbursed only with a valid receipt.”

If the citation attaches only `[D10]`, the claim may lack its condition. If a document `D12` states the complete rule, citing `[D12]` may suffice. This is **support-set coverage**; do not score by finding just one ID from a gold set.

### 5.3. Redundant and Wrong Citations

The sentence “The department head approves [2][4]” has one supporting source (`[2]`) and one non-supporting source (`[4]`). If the rubric requires **every citation to support the claim**, this sentence may pass **claim groundedness** yet fail **strict citation precision**. The evaluation system should record both outcomes to pinpoint the exact issue.

With multiple citations on a sentence, two relationships should be tracked:

- `claim → support_set`: one or more sources **simultaneously required** to prove the claim.
- `claim → cited_links`: all markers the model actually attached to the claim.

Score separately whether a complete support set is cited and whether **no redundant or wrong citations** are present.

## 6. Defining Metrics and Denominators

There is no single standardized citation metric suite for every RAG project. The metrics below are **transparent definitions for this lesson's evaluation framework**; when comparing systems, apply the exact same rubric and unjudged-item policy.

Let `C` be the set of **factual claims to score**, and `E` be the set of final evidence blocks supplied to the model:

| Metric | Suggested Definition | Watch Out For |
| --- | --- | --- |
| **Grounded claim rate** | `SUPPORTED` claims divided by total eligible claims | Report `UNJUDGED` separately; never auto-mark as supported |
| **Contradiction rate** | `CONTRADICTED` claims divided by total eligible claims | Distinguish from missing evidence |
| **Citation validity rate** | Citation links whose marker maps to valid evidence divided by total citation links | Measures structure only, not semantic support |
| **Citation support precision** | Claim–citation links judged as supporting the claim divided by scored claim–citation links | Each link must be semantically judged; optionally report wrong/redundant links |
| **Citation-supported claim coverage** | **Citation-required** claims with a complete proving citation set divided by total citation-required claims | A claim with a marker whose support set is incomplete is not covered |
| **Answer completeness** | Required facts accurately stated divided by total required facts in gold set | Distinct from faithfulness to context; measures coverage of key points |
| **Citation abstention rate** (if applicable) | Rate of questions flagged as lacking evidence that appropriately decline to conclude | Score separately on unanswerable question cohorts |

**Hand calculation example.** An answer has four claims to score:

| Claim | Groundedness Label | Citation Links | Link Evaluation |
| --- | --- | --- | --- |
| `C1`: 3 business days | `SUPPORTED` | `[1]` | [1] supports |
| `C2`: department head approves | `SUPPORTED` | `[2]`, `[4]` | [2] supports, [4] does not support |
| `C3`: over-cap needs finance approval | `SUPPORTED` | None | Missing citation |
| `C4`: HR always sends confirmation email | `NOT_ENOUGH_INFO` | `[9]` | [9] does not exist |

Suppose the rubric requires all four claims to be cited, and the three mandatory gold facts are `C1, C2, C3`. Then:

- **Grounded claim rate = 3/4 = 75%**. Claim C3 is supported by evidence even though the model forgot to cite it.
- **Citation validity rate = 3/4 = 75%** because out of four citation links, `[1], [2], [4]` have valid targets while `[9]` does not exist.
- **Citation support precision = 2/4 = 50%** under a policy that scores invalid/broken links as unsupported. The two supported links are `C1→[1]` and `C2→[2]`. Under a convention counting only valid links, the value would be `2/3`; always publish the denominator.
- **Citation-supported claim coverage = 2/4 = 50%** because C1 and C2 each have at least one complete citation set; C3 lacks a citation and C4 has an invalid citation.
- **Answer completeness = 3/3 = 100%** if C1–C3 are the three gold facts and are expressed accurately. Thus high completeness does **not** guarantee strong groundedness or citations.

If a judge returns `UNJUDGED` due to a missing context snapshot, report the excluded count and reason. Never fold unjudged cases into denominators in ways that make scores look artificially better or worse.

## 7. Preparing a Provenance-Aware Evaluation Dataset

A case may include the **question**, **final context**, **answer**, **gold claims**, **source list**, and **citation mappings**. Useful fields:

| Field | Meaning |
| --- | --- |
| `case_id`, `run_id`, `trace_id`, `call_id` | Identifies the case and exact model call |
| `question`, `answer` | Question and actual generated answer |
| `corpus_version`, `prompt_version`, `model_version` | Regression comparison across runs |
| `final_context_blocks` | Post-transformation evidence blocks with `marker`, `source_id`, `revision`, `text`, or snapshot ref |
| `claims` | `claim_id`, text, position in answer, and citation markers |
| `required_facts` | Mandatory facts for evaluating completeness |
| `acceptable_support_sets` | Sets of source IDs capable of supporting a claim, expressing AND/OR combinations |
| `judge_version`, `rubric_version` | Keeps evaluation reproducible |

**Hypothetical** case example (abbreviated; verbatim texts stored in test fixtures):

```json
{
  "case_id": "travel-claims-001",
  "call_id": "req-10-answer-1",
  "corpus_version": "travel-policy-v3",
  "question": "When to submit, who approves, when is extra approval needed?",
  "final_context_blocks": [
    {
      "marker": "1",
      "source_id": "D01",
      "revision": "v3",
      "text": "Submit at least 3 business days ahead, except confirmed emergencies."
    },
    {
      "marker": "2",
      "source_id": "D02",
      "revision": "v3",
      "text": "The department head approves travel requests."
    },
    {
      "marker": "3",
      "source_id": "D03",
      "revision": "v3",
      "text": "Expenses above the cap require additional finance approval."
    }
  ],
  "answer": "Submit at least 3 business days ahead [1]; department head approves [2]. When over cap, finance approval is needed [3].",
  "claims": [
    {
      "claim_id": "C1",
      "text": "Normally submit at least 3 business days in advance.",
      "citation_markers": ["1"],
      "acceptable_support_sets": [["D01"]]
    },
    {
      "claim_id": "C2",
      "text": "The department head approves.",
      "citation_markers": ["2"],
      "acceptable_support_sets": [["D02"]]
    },
    {
      "claim_id": "C3",
      "text": "Over-cap expenses need additional finance approval.",
      "citation_markers": ["3"],
      "acceptable_support_sets": [["D03"]]
    }
  ],
  "required_facts": ["C1", "C2", "C3"],
  "rubric_version": "grounding-v1"
}
```

This is an illustrative schema, not a default Spring AI format. The `acceptable_support_sets` field holds source sets **verified by human reviewers**—never infer them from what the model happened to cite. If a claim requires `D10` **and** `D11` together, represent it as `[["D10","D11"]]`; if `D12` alone states the complete rule as an alternative, represent it as `[["D10","D11"],["D12"]]`.

**Data boundary:** A source present in `retrieved_candidates` that did not survive into `final_context_blocks` cannot be treated as evidence provided to the model. Citation markers on the answer must be checked against the **final context of the exact same `call_id`**, not loosely against the entire vector store.

## 8. Scoring Workflow: Deterministic, Semantic, and Human Review

A robust evaluation pipeline layers checks instead of asking an LLM to output a single “correct/incorrect” verdict.

### Step 1 — Deterministic Structural Checks

Check marker syntax, marker existence, matching call/revision mapping, missing citations, duplicate IDs, and claim counts. These defects are detectable **without a judge model**.

### Step 2 — Claim Extraction and Linguistic Checks

Split claims into atomic propositions while preserving negations, exceptions, quantities, effective dates, and conditions. If using an LLM for extraction, validate against a human-annotated sample; extraction errors can systematically corrupt groundedness scores.

### Step 3 — Claim–Evidence Evaluation

For each claim, check **all passages in the final context** to assign `SUPPORTED`, `CONTRADICTED`, `NOT_ENOUGH_INFO`, or `PARTIALLY_SUPPORTED`. Next, inspect **only the cited passages** to decide attribution/citation support.

A sentence can be grounded in the prompt overall yet **miscite** a different source. Therefore, run two distinct evaluations:

- `grounded_against_all_context`: is sufficient evidence present *somewhere* in the final context?
- `supported_by_cited_context`: do the sources the model *actually cited* contain sufficient evidence?

### Step 4 — Factual Correctness Against Authoritative Sources

To score factual correctness, compare claims against an independent authoritative source or the currently effective policy version, not merely the prompt the model received. Sources “v3” and “v2” can conflict; establish which version applies at the question's reference time.

### Step 5 — Aggregate and Record Rationales

For failing claims, store `claim_id`, `reason_code`, reference source, evidence quote, and trace ID; prioritize reproducible diagnostics over a single aggregate score. Also save judge model version, prompt, rubric, sampling settings, and human-reviewer disagreements when applicable.

## 9. Java Code: Checking Citations at the Structural and Support-Set Level

The following Java 17+ example **is independent of Spring AI version**. It uses the final prompt's `marker → source_id` map and labeled `acceptableSupportSets` to:

- Detect uncited claims, nonexistent markers, and unlabeled claims.
- Check whether the cited source IDs cover **at least one support set** recognized as sufficient for the claim.
- State explicitly that this is an **ID-level precondition check**, *not* semantic verification that the passage text actually proves the claim.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class CitationStructureAuditor {
    private CitationStructureAuditor() {}

    public record Claim(
            String id, String text, List<String> citationMarkers) {}

    // Each element in the list is a set of source IDs required SIMULTANEOUSLY.
    // Different elements in the list represent alternative ways to prove the claim.
    public record GoldClaim(
            String id, List<Set<String>> acceptableSupportSets) {}

    public enum Status {
        UNJUDGED, NO_CITATION, UNKNOWN_MARKER,
        MISSING_REQUIRED_SOURCES, SOURCE_SET_COVERED
    }

    public record Finding(
            String claimId, Status status,
            Set<String> citedSourceIds,
            Set<String> unknownMarkers) {}

    public static List<Finding> audit(
            List<Claim> claims,
            Map<String, String> finalContextMarkerToSourceId,
            Map<String, GoldClaim> goldClaims) {
        Objects.requireNonNull(claims);
        Objects.requireNonNull(finalContextMarkerToSourceId);
        Objects.requireNonNull(goldClaims);

        List<Finding> results = new ArrayList<>();
        for (Claim claim : claims) {
            GoldClaim gold = goldClaims.get(claim.id());
            Set<String> sourceIds = new HashSet<>();
            Set<String> unknown = new HashSet<>();

            for (String marker : claim.citationMarkers()) {
                String sourceId = finalContextMarkerToSourceId.get(marker);
                if (sourceId == null) {
                    unknown.add(marker);
                } else {
                    sourceIds.add(sourceId);
                }
            }

            Status status;
            if (gold == null) {
                status = Status.UNJUDGED;
            } else if (claim.citationMarkers().isEmpty()) {
                status = Status.NO_CITATION;
            } else if (!unknown.isEmpty()) {
                status = Status.UNKNOWN_MARKER;
            } else {
                boolean covered = gold.acceptableSupportSets().stream()
                        .filter(set -> !set.isEmpty())
                        .anyMatch(sourceIds::containsAll);
                status = covered
                        ? Status.SOURCE_SET_COVERED
                        : Status.MISSING_REQUIRED_SOURCES;
            }
            results.add(new Finding(
                    claim.id(), status,
                    Set.copyOf(sourceIds), Set.copyOf(unknown)));
        }
        return List.copyOf(results);
    }
}
```

Example invocation with three claims from the hypothetical policy:

```java
import java.util.List;
import java.util.Map;
import java.util.Set;

// Example snippet inside a method; the auditor record types are used directly.
var claims = List.of(
        new CitationStructureAuditor.Claim(
                "C1", "Submit 3 business days ahead", List.of("1")),
        new CitationStructureAuditor.Claim(
                "C2", "Department head approves", List.of("4")),
        new CitationStructureAuditor.Claim(
                "C3", "Over-cap needs finance approval", List.of()));

var gold = Map.of(
        "C1", new CitationStructureAuditor.GoldClaim(
                "C1", List.of(Set.of("D01"))),
        "C2", new CitationStructureAuditor.GoldClaim(
                "C2", List.of(Set.of("D02"))),
        "C3", new CitationStructureAuditor.GoldClaim(
                "C3", List.of(Set.of("D03"))));

var findings = CitationStructureAuditor.audit(
        claims,
        Map.of("1", "D01", "2", "D02", "3", "D03", "4", "D07"),
        gold);
// C1 -> SOURCE_SET_COVERED
// C2 -> MISSING_REQUIRED_SOURCES because marker 4 points to D07
// C3 -> NO_CITATION
```

**Important limitation:** The `SOURCE_SET_COVERED` status only states that *the cited source IDs cover a labeled support set*. It does not prove that the wording in the **actual block inserted into the prompt** remained intact, or that the model reasoned validly. Document `D01` might have been truncated to drop “business”; the auditor above cannot detect that. To score groundedness or semantic citation precision, add a step comparing claims against the **final text snapshot** via human reviewers, business rules, or a calibrated LLM judge.

A claim with a redundant citation can also receive `SOURCE_SET_COVERED`: e.g., `[2][4]` for claim C2. If the rubric requires **every link to support the claim**, evaluate each link individually. Never label the output of the class above as “citation semantic accuracy.”

## 10. Connecting with Spring AI and API Versions

In Spring AI, retrieval may be performed by `VectorStore` or an advisor before calling `ChatModel`. How you extract the `Document` list, advisor context, and response objects **depends on your active Spring AI version**. Therefore, evaluation integration should have two layers:

1. **Capture adapter:** captures `question`, `final prompt/messages`, evidence mapping, and `answer` at genuinely observable boundaries, along with `request_id`/`call_id`. If an advisor injects context automatically, capture **after** the last advisor modifies messages—immediately before `ChatModel`, or at the provider adapter when the outbound payload is needed.
2. **Independent evaluator:** runs Java structural checks, claim–evidence verification, and rubric scoring. It consumes the application's normalized schema and stays decoupled from any specific advisor's metadata key names.

### Distinguishing Three Evaluation Sources in Spring AI

| Data | Where It Comes From | Purpose in Testing |
| --- | --- | --- |
| `retrieved_document_ids` | Retriever output or advisor context if API supports it | Retrieval `Precision@K`, `Recall@K` |
| `final_context_blocks` and `marker_to_source` | Prompt/messages captured at the model boundary | Groundedness and citation attribution |
| `answer` and `usage` | Model call output and provider metadata (if provided) | Answer relevance, completeness, latency/tokens/cost |

Spring AI provides evaluator concepts such as `RelevancyEvaluator` and `FactCheckingEvaluator` in supported versions. When using those evaluators, **verify the exact version's contract**: what inputs are required, what boolean/score is returned, which judge model is used, and whether it verifies **claim-citation links** or only scores the answer overall. Do not treat a generic “fact checking passed” as proof that every citation marker is accurate.

Suggested integration pipeline:

```text
case_id / request_id
    |
    +-- retrieval observation
    |      +-- candidate IDs, ranks, corpus/index version
    |
    +-- final-context capture at ChatModel boundary
    |      +-- call_id, ordered context blocks, source revisions
    |      +-- marker_to_source map, prompt digest/snapshot reference
    |
    +-- model response
    |      +-- answer, citations, model/prompt version
    |
    +-- evaluation
           +-- claim extraction and required-fact matching
           +-- deterministic marker checks
           +-- semantic claim–evidence and citation checks
           +-- factual correctness vs authoritative gold
           +-- metrics + reason codes + trace link
```

### When Using Tool Calling

For example, the model calls `searchPolicies` and receives tool data on a **later turn**. Tool output at `tool-1` cannot count as evidence present in `call-1` if the model only receives the tool message in `call-2`. To score groundedness, link `source_id`, `tool_call_id`, `call_id`, and the tool output snippets actually present in that call's messages.

Tool success does not equal citation accuracy: the model may receive accurate SQL results yet cite marker `[1]` belonging to a different vector document, or ignore a condition in the tool output. Verify **per-claim provenance** across both advisor documents and tool responses.

## 11. LLM-as-a-Judge: Clear Rubrics and Limitations

An LLM can assist evaluation when a claim requires semantic reasoning hard to express in rules. However, using a judge model does not manufacture ground truth. Pass **only** the data needed for scoring: the question, specific claim, context blocks with IDs/markers, cited sources, and the rubric.

Illustrative rubric for **a single claim**:

| Score | Groundedness | Expected Explanation |
| --- | --- | --- |
| 2 | `SUPPORTED` | Evidence confirms the entire claim, including conditions, scope, negation, and quantities |
| 1 | `PARTIALLY_SUPPORTED` | Partial support, but omits an important condition or exception |
| 0 | `NOT_ENOUGH_INFO` or `CONTRADICTED` | Insufficient source or contradicting source; must state which type |
| N/A | `UNJUDGED` | Insufficient data/quality to score |

Fields to request from the judge: `claim_id`, `groundedness_status`, `citation_support_status`, `supporting_markers`, `contradicting_markers`, `reason`, and `confidence/uncertainty` if an appropriate convention is defined. Do not treat self-reported confidence values as calibrated probabilities.

Conceptual judge prompt example:

```text
Role: verify a single claim against the provided sources.
Inputs:
  - question, claim, citation markers
  - final-context blocks with markers and sources
Instructions:
  1. Assess whether the claim is supported by any context block.
  2. Separately assess whether the sources cited by the claim are sufficient to support it.
  3. Preserve conditions, effective dates, quantities, negations, and exceptions.
  4. Cite markers and short evidence quotes; do not infer from outside knowledge.
  5. If evidence is insufficient, return NOT_ENOUGH_INFO or UNJUDGED.
```

**Calibrate before deployment:** build a sample annotated by domain experts; measure agreement between the judge and human raters, especially on negations, multi-source clauses, conflicting sources, and answers whose text is right yet citations are wrong. Pin the judge model version, rubric, prompt, and temperature/seed, and consider repeat runs if outputs fluctuate.

## 12. Observing Quality Across Versions

Offline scoring reveals quality on a test suite; metrics and traces reveal where regressions occur in the live pipeline. For each `case_id`, record:

| Data | Meaning |
| --- | --- |
| `retriever/index/corpus_version` | Did data or source ordering change? |
| `prompt/model/judge/rubric_version` | Did generation/scoring prompts or models change? |
| `request_id`, `trace_id`, `call_id` | Trace the exact model call and evidence |
| `retrieved_count`, `context_count`, `truncated_count` | Were documents lost before the prompt? |
| `grounded_claim_rate`, `citation_validity_rate`, `citation_support_precision` | Did claim or citation quality regress? |
| `input/output_tokens`, `latency_ms`, `estimated_cost` | Did quality trade off against cost and latency? |
| `judge_failures`, `unjudged_claim_count` | Are results incomplete/unreliable due to instrumentation or the judge? |

Hypothetical example when moving from version A to version B:

| Metric on the Same Case Set | A | B | What to Investigate |
| --- | ---: | ---: | --- |
| `Retrieval Recall@5` | 0.86 | 0.94 | B finds more sources |
| `Final-context fact coverage` | 0.85 | 0.82 | B may be losing evidence via truncation/compression |
| `Grounded claim rate` | 0.92 | 0.84 | Model generates more unsupported claims |
| `Citation support precision` | 0.91 | 0.73 | Citation mapping, rubric, or prompt may have shifted |
| p95 latency (seconds) | 2.0 | 3.2 | Longer context or extra calls |

These numbers are **illustrative only** and do not prove root cause. Inspect individual cases: did retrieval return enough sources, did an advisor truncate blocks, did the model misapply a condition, were citation markers renumbered wrongly during rendering, or did the judge version change?

**Keep data safe:** Never store raw prompts, internal document text, API keys, or personal data in widely propagated metric labels or span attributes. Store `manifest_ref`, normalized IDs, and counts in traces; keep content needed for verification in an encrypted, access-controlled audit store with appropriate retention. Hashes of very short strings can also risk guessing attacks; protect fingerprints according to risk.

## 13. Regression Evaluation Workflow for Groundedness and Citations

1. **Freeze data:** question set, corpus version, context snapshots, gold claims, required facts, and rubric; keep a holdout set unused during tuning.
2. **Capture exact context:** record the segments that actually reached `ChatModel` per `call_id`, including advisor, memory, and tool sources.
3. **Run deterministic checks:** marker mapping, nonexistent citations, missing citations, duplicate markers, revisions, and access scopes.
4. **Score claim–evidence:** extract claims, verify groundedness against full context and attribution against cited sources only.
5. **Score factual correctness separately:** compare against golden/currently effective sources to catch answers grounded in stale or wrong data.
6. **Aggregate with explanations:** report case count, claim count, link count, `UNJUDGED` rate, per-reason-code counts, cohort metrics, and variance if using a non-deterministic judge.
7. **Compare baseline and candidate:** examine deltas across cohorts (multi-hop, negations, numeric facts, new docs, tool calling, unanswerable), plus p50/p95 latency, tokens, and cost.
8. **Review critical failures:** have domain experts inspect multi-source, exception-clause, version-conflict, or high-risk cases before release decisions.

There is no universal threshold such as “minimum 95% citation accuracy” for every application. Sensitive decision-support tasks require stricter bars than note summarization. Set thresholds based on risk, label reliability, and real user value.

## 14. Practice Exercise

Consider the same business travel question from Section 3. In the *final prompt* of the model call, only the following remain:

```text
[1] D01: Submit requests at least 3 business days in advance,
         except in confirmed emergencies.
[2] D02: The department head approves requests.
[4] D07: Maximum meal allowance is 150,000 VND/day.
```

**Note:** `D03` appeared in the retrieval list, but **was dropped from the final prompt**.

The model answers:

> “Requests must be submitted at least 3 business days in advance [1]. The department head approves [4]. If expenses exceed the cap, finance will provide additional approval [3]. There are no exceptions to the deadline [1].”

**Tasks:**

1. Extract at least four atomic claims and indicate which claims are grounded in the **overall final context**.
2. Check each citation `[1]`, `[4]`, `[3]`, and `[1]`: which marker does not exist, and which exists yet fails to support the claim?
3. Across the four claims, compute **grounded claim rate** under a rubric requiring full support; compute **citation validity rate** over citation links; explain the denominators.
4. Why cannot the presence of `D03` in `retrieved_candidates` be used to score the finance claim as grounded?
5. Propose an experiment to separate retrieval/context-assembly failures from generation failures.

### Suggested Answers

1. `C1` (“submit at least 3 business days in advance”) is supported by `[1]`; `C2` (“department head approves”) is supported by the **overall context** at `[2]`; `C3` (“over-cap requires finance approval”) has **no evidence** in the final prompt; `C4` (“there are no exceptions”) **contradicts** `[1]`.
2. `C1→[1]`: valid marker and supports the claim. `C2→[4]`: marker exists, but only discusses meal allowance, **does not support the claim**. `C3→[3]`: marker **does not exist in the final context** even though D03 was retrieved. `C4→[1]`: marker exists, yet **contradicts the claim** because `[1]` includes an exception.
3. **Grounded claim rate = 2/4 = 50%** because only C1 and C2 are supported by the overall context. **Citation validity rate = 3/4 = 75%** because out of four citation links, `[1], [4], [1]` have valid targets while `[3]` does not exist. Only **1/4** links actually supports its claim: C1→[1].
4. Groundedness must be scored against content **actually provided to the model**, not against candidates that might not have entered the prompt; D03 is absent from the final context.
5. Compare the current-context call against an **oracle context** containing complete `D01, D02, D03` while holding the model, prompt, and rubric constant. If adding oracle context resolves the missing-evidence failure on C3, review context selection/truncation; if the model still miscites [4] or ignores the exception, investigate generation, citation formatting, and reasoning.

## Key Takeaways

- **Groundedness** asks whether a claim is supported by the **provided final context**; **factual correctness** asks whether it matches authoritative truth or reality.
- **Correct citations have two layers:** the marker/link must be valid, and **the exact cited passage must support the claim**. Having an existing source is insufficient to prove a right citation.
- **Decompose claims to diagnose:** separate `SUPPORTED`, `CONTRADICTED`, `NOT_ENOUGH_INFO`, `PARTIALLY_SUPPORTED`, and `UNJUDGED`; preserve conditions, negations, numbers, and versions.
- **Report multiple metrics with clear denominators:** grounded claim rate, citation validity, citation support precision, and citation-supported claim coverage measure different aspects.
- **Provenance and observability are essential:** record exact context per `call_id`, source/prompt/model versions, traces, tokens, latency, cost, and failure rationales to fix the exact failing layer in Spring AI.
