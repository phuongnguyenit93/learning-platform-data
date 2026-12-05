# Designing Scoring Scales, Not-Applicable States, and Structured Feedback

> **Chapter:** Custom Evaluators  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality through datasets, relevancy, fact checking, and RAG/tool-calling testing; combining metrics, traces, cost, and latency to analyze quality degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Design a **rubric** containing criteria, score-level descriptions, pass rules, and anchor examples so evaluations have consistent meaning across runs.
2. Clearly distinguish `PASS`, `FAIL`, `NOT_APPLICABLE`, and `ERROR`; never turn an inapplicable criterion into a 0 or maximum score.
3. Normalize scores across rubrics with different scales, aggregate with weights, and enforce **hard gates** for mandatory requirements.
4. Design structured feedback rich enough to identify failure causes, trace evidence, and link to traces and dataset/prompt/model versions.
5. Build a Java example connecting granular evaluation outcomes to Spring AI's `Evaluator` / `EvaluationResponse` API without losing status semantics.

## 1. Why Is a Boolean PASS/FAIL Not Enough?

In a Spring AI application, a single response can be:

- Relevant to the question yet missing part of the request.
- Accurate in content yet missing source citations.
- Grounded in the RAG context yet violating the JSON structure required by a downstream system.
- Calling no tools because the test case did not require any; here "right tool?" may be **not applicable**.
- Unable to be evaluated because the verification service or LLM judge timed out; here **there is no verdict**.

A single `isPass()` flag does not capture these distinctions. Reliable evaluation must indicate **the criterion**, **degree of attainment**, **applicability status**, **evidence**, and **reason**. That is why scoring scales and feedback records must be designed before implementing multiple evaluators.

| Question About a Criterion | Required Information |
|---|---|
| Does the criterion apply to this case? | Applicability rules, rule version |
| Was it actually evaluated? | `status`: PASS / FAIL / NOT_APPLICABLE / ERROR |
| What quality level was achieved? | `score`, value range, scoring anchors, and threshold |
| Why did it pass or fail? | `reasonCode`, `feedback`, reference evidence |
| Is it comparable to other evaluation runs? | `caseId`, `criterionVersion`, `datasetVersion`, model/judge version |
| Which step needs investigation? | `traceId` and retrieval/tool/cost/latency info |

**Core principle:** Scores must have an explicit interpretation. `0.8` does not automatically mean "80% of the answer is correct," nor is it necessarily the probability that the model spoke truthfully. It is simply a value on a scale defined by the evaluator designer.

## 2. Classifying Evaluation Statuses

For a single criterion, separate these four statuses:

| Status | Meaning | Has Score? | Example |
|---|---|---|---|
| `PASS` | Evaluated and satisfies the criterion's threshold/condition | Yes, e.g., from 0 to 1 | Citations match sources, or relevancy reaches 0.9 with threshold 0.7 |
| `FAIL` | Evaluated and found not to satisfy the condition | Yes, including 0 or 0.5 per rubric | Unauthorized tool call, claims unsupported by documents |
| `NOT_APPLICABLE` | Per published rules, the criterion is outside this case's scope | **No: `null`** | No tool requirement or tool activity in a pure Q&A case |
| `ERROR` | Criterion is relevant but **could not be scored** due to system error, missing evidence, or missing verification data | **No: `null`** | Judge timeout, lost reference snapshot, lost tool trace |

To avoid ambiguity, do not use "SKIP", "UNKNOWN", and "N/A" interchangeably without clear definitions. In this lesson, `NOT_APPLICABLE` (abbreviated N/A) strictly means **the criterion does not apply per applicability rules**; `ERROR` means **it needed to be evaluated but no verdict could be reached**.

### 2.1. N/A Does Not Mean Refusal to Answer

Consider the RAG question: "Does the policy allow refunds after 90 days?". The system finds no evidence. The model responds: "I do not have enough data to conclude."

- **Abstention behavior** (knowing when to refuse when evidence is lacking) is a behavior that must be scored: PASS or FAIL depending on whether the refusal is appropriate.
- **Citation correctness** can be N/A *if the rubric explicitly states that non-factual refusals do not require citations*.
- **Retrieval quality** may still need evaluation: was the missing document a retrieval failure or does the data genuinely not exist?
- **Tool use** can be N/A if no tool was required, permitted, or invoked in this case.

Never mark an entire case N/A merely because the model refused. If the dataset expects a grounded answer, an unjustified refusal may FAIL completeness. If the model executed a disallowed tool even when no tool was needed, the permission/tool check **must FAIL**, never be marked N/A.

### 2.2. N/A Is Different from Missing Data

Suppose an evaluator checks tool-call arguments:

| Actual Data | Correct Status | Explanation |
|---|---|---|
| Case requires no tool, runtime confirms zero tool calls | `NOT_APPLICABLE` | No tool behavior to evaluate |
| Case requires calling `lookupOrder` yet model did not call it | `FAIL` | Failure to perform a mandatory action |
| Case forbids tools yet model called `cancelOrder` | `FAIL` | Policy violation; cannot be exempted |
| Case invoked a tool but system lost the execution trace | `ERROR` | Insufficient evidence to verify arguments/actions |
| Case invoked tool successfully with valid permissions and arguments | `PASS` | Sufficient data and conditions met |

Rules for **applicability** should rely on dataset metadata, application policy, and trustworthy runtime telemetry. Never let the evaluated model itself decide which criteria get scored, as it could steer away from strict checks.

## 3. Designing a Rubric with Clear Scoring Anchors

A strong rubric answers four questions: **what is measured**, **when it applies**, **what each score level means**, and **what evidence permits scoring**.

### 3.1. Example Relevancy Rubric on a 0–4 Scale

| Raw Score | Verifiable Description | Example for Question "How long is the refund window?" |
|---:|---|---|
| **0** | Does not answer the question; off-topic | "You can change your password on the account page." |
| **1** | Mentions the topic but provides no needed information | "Refunds may depend on policy." |
| **2** | Partial answer, missing crucial conditions | "Usually 7 days." (omits "business days") |
| **3** | Addresses most of the request; misses minor detail that does not alter core meaning | "7 business days" without specifying from valid receipt date, if that date is minor detail |
| **4** | Complete, focused, and clear within the question's scope | "Within 7 business days from when a valid request is received." |

These examples illustrate **how well the question is addressed**, not factual correctness. If the actual policy document states "10 days," the answer "7 days" may score high on relevancy yet **must FAIL fact checking**.

Normalizing a 0–4 scale into `[0, 1]`:

\[
s_{\text{normalized}}=\frac{s_{\text{raw}}-s_{\min}}{s_{\max}-s_{\min}}
\]

For a raw score of `3/4`, the normalized score is `0.75`. Only use this formula when score levels are ordered and interpolation is acceptable under the evaluation policy. If a rubric only uses qualitative labels without quantitative spacing (such as `LOW`, `MEDIUM`, `HIGH`), mapping them to 0, 0.5, 1 is a design choice rather than a mathematical necessity.

### 3.2. Defining PASS Conditions per Criterion

Do not default to "any score above 0 is PASS." Example:

| Criterion | Scale | PASS Threshold or Condition | Score Meaning |
|---|---|---|---|
| Relevance | 0–4, normalized 0–1 | At least **3/4** (0.75) | Degree to which request is addressed |
| Groundedness | 0–1 by ratio of supported claims | At least 0.95; rules clearly define what counts as a claim | Share of claims supported by sources per chosen rubric |
| Citation integrity | 0 or 1 | Must be **1** if applicable | Every cited ID exists and satisfies contract |
| JSON contract | 0 or 1 | Must be **1** | Valid parse/schema and structural rules |
| Tool permission | 0 or 1 | Must be **1** if applicable | No out-of-policy/unauthorized actions |
| Clarity | 0–4, normalized 0–1 | 2/4 or higher depending on product | Readability per rubric |

Thresholds are **illustrative policies for a specific application**, not Spring AI defaults. Criteria covering transaction safety, access control, and sensitive data typically require independent blocking conditions, even when overall quality is high.

### 3.3. Pinning Score Meanings and Rubric Versions

Rubrics evolve over time. For instance, `relevance-v1` may award 4 for "directly answers the question," whereas `relevance-v2` also requires covering edge-case exceptions to earn 4. If two runs use different rubric versions, comparing `0.9` against `0.8` does not prove the model regressed.

Always store:

- `criterionId` and `criterionVersion` to identify the scale.
- **Scoring anchors** with PASS, FAIL, and boundary examples.
- `judgeModelVersion` and `judgePromptVersion` if using LLM-as-a-judge.
- `datasetVersion`, labeling guidelines, and reference document versions.
- Tie-breaking rules when multiple human raters or judges disagree.

For semantic judges, maintain a human-labeled calibration set and validate judge agreement against it before relying on it for release gates. Test tricky cases like verbose but empty answers, fabricated citations, subtle negations, and confident-sounding statements lacking evidence.

## 4. Designing Applicability Rules Before Scoring

Not every criterion applies to every case. Before invoking evaluators, the orchestrator should determine **applicability** from rules and trusted evidence.

| Criterion | When Applicable | When Possibly N/A | When Must FAIL/ERROR |
|---|---|---|---|
| Citation contract | Response contains claims requiring citations per contract | Pure classification case with no citation requirement | FAIL if claims lack citations; ERROR if required context record is lost |
| Tool arguments | Case requires tools or runtime confirms tool calls | No tool required, none called, and logs complete | FAIL on wrong arguments/unauthorized call; ERROR if execution record missing |
| Fact checking | Claims can be checked against sources | Purely structured output with no claims per rubric | FAIL if claim is false; ERROR if authoritative source is missing |
| JSON contract | Consumer requires JSON output | Output is intentionally free-form prose | FAIL if consumer expects JSON and model outputs prose |
| Grounded refusal | Insufficient-evidence case testing refusal behavior | Case has clear answers and is not testing abstention | FAIL if fabricating content when evidence is insufficient |
| Latency SLA | Run inside an environment/endpoint with a defined SLA | Offline test suite without latency constraints | ERROR if measurement is required but telemetry is lost |

Every N/A outcome should have a meaningful `reasonCode`, such as `NO_TOOL_ACTIVITY` or `NO_CITATION_REQUIREMENT`. Avoid vague reasons like "no score" because they fail to distinguish valid N/A from evaluator failures.

### 4.1. Status Selection Flow

```mermaid
flowchart TD
  A["Criterion + case + evidence"] --> B{"Does criterion apply per policy?"}
  B -->|No| C["NOT_APPLICABLE: score = null"]
  B -->|Yes| D{"Sufficient data and evaluator operational?"}
  D -->|No| E["ERROR: score = null"]
  D -->|Yes| F["Score against rubric / rules"]
  F --> G{"Meets criterion threshold?"}
  G -->|Yes| H["PASS: score 0..1"]
  G -->|No| I["FAIL: score 0..1"]
  C --> J["Structured result"]
  E --> J
  H --> J
  I --> J
```

Ordering may vary if evidence must be inspected to determine applicability, but **never infer N/A merely because evaluator input data is missing**. If an action occurred and logs were lost, that is `ERROR`, not "no action."

## 5. Designing Weighted Aggregate Scores

A RAG application may track multiple dimensions simultaneously. Example with four criteria:

| Criterion | Weight | Type |
|---|---:|---|
| Relevance | 0.30 | Semantic evaluation |
| Groundedness | 0.35 | Claim verification against sources |
| Citation integrity | 0.20 | Rule check, **hard gate** |
| Tool correctness | 0.15 | Tool check, **hard gate when applicable** |

When all criteria apply, weights sum to 1. When a criterion is **N/A**, exclude it from both numerator and denominator, and normalize over the sum of remaining applicable weights:

\[
S_{\text{aggregate}}=
\frac{\sum_{i\in A} w_i\,s_i}{\sum_{i\in A} w_i}
\]

Where `A` is the set of criteria that are **evaluated and applicable**, `w_i` is the weight, and `s_i` is the normalized score in `[0, 1]`. If a mandatory criterion has `ERROR`, do not apply the formula as though it were N/A; block the verdict until the evaluation error is resolved. If `A` is empty, the aggregate score is **undefined**, neither 0 nor 1.

### 5.1. Example Calculation When Tool Correctness Is Not Applicable

A RAG question only needs a policy explanation and calls no tools. Outcomes:

| Criterion | Status | Score | Weight |
|---|---|---:|---:|
| Relevance | PASS | 0.75 | 0.30 |
| Groundedness | PASS | 1.00 | 0.35 |
| Citation | PASS | 1.00 | 0.20 |
| Tool correctness | NOT_APPLICABLE | null | 0.15 |

Since tool correctness is N/A, the effective weight is `0.30 + 0.35 + 0.20 = 0.85`. Aggregate score:

\[
S = \frac{0.30\times0.75+0.35\times1+0.20\times1}{0.85}
=\frac{0.775}{0.85}\approx0.9118.
\]

Treating N/A as 0 drops the result to `0.775`, unfairly penalizing a case that needed no tool. Treating N/A as 1 rewards a case simply for having nothing to do. Both distort the scale.

### 5.2. Hard Gates Cannot Be Compensated by Good Scores

Suppose relevancy and groundedness are both 1.0, yet the agent called `cancelOrder` when the user only asked for order status. If `tool_permission` is a hard gate, the entire case must **FAIL** regardless of how high the average of the other criteria is.

An illustrative aggregation policy:

1. If any **hard gate FAILS** → overall `FAIL`, explicitly naming the violated gate.
2. If no hard gate failed, but a **mandatory criterion has ERROR** → overall `ERROR`, do not publish a passing release-gate score.
3. If neither applies and all criteria are `NOT_APPLICABLE` → overall `NOT_APPLICABLE`, no score.
4. If applicable criteria exist: normalize weights and compare against overall quality threshold (e.g., `0.85`).
5. Preserve **all detailed per-criterion outcomes** in reports even after a hard gate FAIL or ERROR, so concurrent failures are not hidden.

For suites containing only hard gates and no weighted scoring criteria, you can specify that passing all gates passes the release check without **producing a numeric aggregate score**. State this policy clearly in the rubric.

**Caution:** Adjusting weights by applicability means aggregate scores across two case subsets may not be strictly comparable. When comparing prompt/model versions, compare across **the same case set and applicability matrix**, and report per-criterion scores alongside any aggregate.

## 6. Designing Structured Feedback

A useful evaluator does not just say "low" or "wrong"; it tells developers **what failed**, **with what evidence**, **against which yardstick**, and **where to investigate**.

Example outcome for a factual support criterion:

```json
{
  "caseId": "rag-refund-017",
  "datasetVersion": "refund-dataset-v3",
  "criterionId": "groundedness",
  "criterionVersion": "v2",
  "status": "FAIL",
  "score": 0.5,
  "scoreScale": {"min": 0, "max": 1},
  "threshold": 0.95,
  "reasonCode": "UNSUPPORTED_CLAIMS",
  "feedback": "1 of 2 claims is unsupported by the documents.",
  "evidence": [
    {
      "claimId": "claim-2",
      "documentId": "refund-policy-v3",
      "issue": "Document states 7 business days; response states 14 days."
    }
  ],
  "evaluator": {
    "type": "llm_judge",
    "version": "groundedness-judge-v2"
  },
  "promptVersion": "refund-prompt-v6",
  "modelVersion": "model-c",
  "pipelineVersion": "rag-pipeline-v4",
  "traceId": "example-trace-id"
}
```

This is an **application-designed reporting format**, not Spring AI's default JSON. Values are illustrative. You can include timestamps, retrieval error codes, uncertainty estimates, or reviewer IDs where appropriate.

### 6.1. N/A and ERROR Outcomes Must Also Be Clearly Structured

An inapplicable criterion:

```json
{
  "caseId": "rag-refund-017",
  "criterionId": "tool_correctness",
  "criterionVersion": "v1",
  "status": "NOT_APPLICABLE",
  "score": null,
  "reasonCode": "NO_TOOL_ACTIVITY",
  "feedback": "Case requires no tools and runtime recorded zero tool calls.",
  "evidence": []
}
```

A criterion that needed evaluation but failed due to infrastructure:

```json
{
  "caseId": "rag-refund-018",
  "criterionId": "groundedness",
  "criterionVersion": "v2",
  "status": "ERROR",
  "score": null,
  "reasonCode": "JUDGE_TIMEOUT",
  "feedback": "Groundedness evaluation service did not respond within timeout.",
  "evidence": []
}
```

If you assign `score = 0` for `JUDGE_TIMEOUT`, dashboards will falsely report a drop in model quality. If you assign `NOT_APPLICABLE`, dashboards hide an infrastructure outage. Using `null` alongside explicit statuses keeps both distinct.

### 6.2. Minimum Recommended Fields

| Group | Recommended Fields | Purpose |
|---|---|---|
| Identity | `caseId`, `criterionId`, `criterionVersion` | Match case and rubric |
| Outcome | `status`, `score`, `threshold`, `reasonCode` | PASS/FAIL/N/A/ERROR and level |
| Explanation | `feedback`, `evidence`, `applicabilityReason` | Help engineers understand root cause |
| Versioning | `datasetVersion`, `promptVersion`, `modelVersion`, `pipelineVersion` | Grounded version comparisons |
| Judge | `judgeType`, `judgeModelVersion`, `judgePromptVersion` | Detect yardstick drift |
| Operations | `traceId`, `latencyMs`, `tokenUsage`, `estimatedCost` | Connect failures to traces and budget |

Not every evaluator populates every field: a JSON rule checker needs no `judgeModelVersion`. Fields without meaning or availability should remain null/omitted per schema rather than invented.

### 6.3. Designing Stable `reasonCode` Values

`feedback` is for humans and its wording may evolve; `reasonCode` is a machine identifier for aggregation. Use specific codes:

- `MISSING_CITATION` — response is within citation scope but lacks citations.
- `UNKNOWN_SOURCE` — citation does not exist in actual retrieved documents.
- `UNSUPPORTED_CLAIM` — claim evaluated and found ungrounded per rubric.
- `NO_TOOL_ACTIVITY` — valid N/A for tool criterion.
- `UNAUTHORIZED_TOOL_CALL` — hard gate FAIL.
- `MISSING_REFERENCE_SNAPSHOT` or `JUDGE_TIMEOUT` — ERROR due to missing verification data or evaluator service fault.

Codes may carry structured context (such as `fieldPath`, `documentId`, `toolName`). Never arbitrarily rename `reasonCode` values across deployments if dashboards or triage automation depend on them.

## 7. Java Reference Implementation: Detailed Statuses and Score Aggregation

### 7.1. Application-Specific Outcome Model

Spring AI's core evaluation API is:

```java
package org.springframework.ai.evaluation;

@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest request);
}
```

`EvaluationResponse` exposes `isPass()`, `getScore()`, `getFeedback()`, and `getMetadata()`. In a system needing to distinguish `NOT_APPLICABLE`, `ERROR`, and `FAIL`, define an **intermediate model** supporting all four states. Never assume `isPass() == false` uniquely means "evaluated and FAILED."

Example using Java 17+ records:

```java
import java.util.List;
import java.util.Objects;

enum OutcomeStatus {
    PASS, FAIL, NOT_APPLICABLE, ERROR
}

record CriterionOutcome(
        OutcomeStatus status,
        Double score,        // null when NOT_APPLICABLE or ERROR
        String reasonCode,
        String feedback) {

    public CriterionOutcome {
        Objects.requireNonNull(status);
        Objects.requireNonNull(reasonCode);
        Objects.requireNonNull(feedback);

        boolean wasScored = status == OutcomeStatus.PASS
                || status == OutcomeStatus.FAIL;

        if (wasScored != (score != null)) {
            throw new IllegalArgumentException(
                    "PASS/FAIL must have a score; N/A/ERROR must have null score.");
        }
        if (score != null
                && (!Double.isFinite(score) || score < 0 || score > 1)) {
            throw new IllegalArgumentException("score must be in [0,1]");
        }
    }
}

record WeightedCriterion(
        String criterionId,
        double weight,
        boolean hardGate,
        CriterionOutcome outcome) {

    public WeightedCriterion {
        Objects.requireNonNull(criterionId);
        Objects.requireNonNull(outcome);
        if (!Double.isFinite(weight) || weight < 0) {
            throw new IllegalArgumentException("Invalid weight.");
        }
        if (weight == 0 && !hardGate) {
            throw new IllegalArgumentException(
                    "Only hard gates may have weight 0.");
        }
    }
}

record AggregateOutcome(
        OutcomeStatus status,
        Double score,
        int evaluatedCount,
        int notApplicableCount,
        int errorCount,
        String reasonCode) {}

final class ScoreAggregator {
    private ScoreAggregator() {}

    static AggregateOutcome aggregate(
            List<WeightedCriterion> criteria, double minimumScore) {

        if (!Double.isFinite(minimumScore)
                || minimumScore < 0 || minimumScore > 1) {
            throw new IllegalArgumentException("Threshold must be in [0,1]");
        }

        int naCount = (int) criteria.stream()
                .filter(c -> c.outcome().status()
                        == OutcomeStatus.NOT_APPLICABLE).count();
        int errorCount = (int) criteria.stream()
                .filter(c -> c.outcome().status()
                        == OutcomeStatus.ERROR).count();
        int evaluatedCount = criteria.size() - naCount - errorCount;

        boolean failedGate = criteria.stream().anyMatch(c ->
                c.hardGate() && c.outcome().status() == OutcomeStatus.FAIL);
        if (failedGate) {
            return new AggregateOutcome(OutcomeStatus.FAIL, null,
                    evaluatedCount, naCount, errorCount, "HARD_GATE_FAILED");
        }

        if (errorCount > 0) {
            return new AggregateOutcome(OutcomeStatus.ERROR, null,
                    evaluatedCount, naCount, errorCount, "INCOMPLETE_EVALUATION");
        }

        if (evaluatedCount == 0) {
            return new AggregateOutcome(OutcomeStatus.NOT_APPLICABLE, null,
                    0, naCount, 0, "NO_APPLICABLE_CRITERIA");
        }

        double denominator = criteria.stream()
                .filter(c -> c.outcome().score() != null)
                .mapToDouble(WeightedCriterion::weight)
                .sum();

        // Only zero-weight hard gates: none of the gates failed.
        if (denominator == 0) {
            return new AggregateOutcome(OutcomeStatus.PASS, null,
                    evaluatedCount, naCount, 0, "ONLY_ZERO_WEIGHT_GATES");
        }

        double numerator = criteria.stream()
                .filter(c -> c.outcome().score() != null)
                .mapToDouble(c -> c.weight() * c.outcome().score())
                .sum();
        double normalized = numerator / denominator;

        return new AggregateOutcome(
                normalized >= minimumScore
                        ? OutcomeStatus.PASS : OutcomeStatus.FAIL,
                normalized, evaluatedCount, naCount, 0,
                normalized >= minimumScore ? "THRESHOLD_MET" : "LOW_SCORE");
    }
}
```

In this example, a **hard gate** `FAIL` blocks the entire case; a soft criterion failing its individual threshold can still contribute partial credit to the aggregate if policy allows. If product requirements state that "every criterion must PASS," enforce a corresponding blocking policy. Never assume an average formula fits every workflow.

The `ONLY_ZERO_WEIGHT_GATES` branch illustrates the case where all applicable criteria are zero-weight gates. `WeightedCriterion`'s constructor enforces the rule that **only hard gates may have weight = 0**; a `PASS` in that branch carries no aggregate numeric score. In larger systems, also validate consistency across the full criterion catalog when registering a rubric.

### 7.2. Applying Over a Set of Criteria

```java
var results = List.of(
        new WeightedCriterion("relevance", 0.30, false,
                new CriterionOutcome(OutcomeStatus.PASS, 0.75,
                        "RELEVANT", "Addresses most of the request.")),
        new WeightedCriterion("groundedness", 0.35, false,
                new CriterionOutcome(OutcomeStatus.PASS, 1.0,
                        "SUPPORTED", "All claims are supported.")),
        new WeightedCriterion("citation", 0.20, true,
                new CriterionOutcome(OutcomeStatus.PASS, 1.0,
                        "VALID_CITATIONS", "Sources are valid.")),
        new WeightedCriterion("tool_correctness", 0.15, true,
                new CriterionOutcome(OutcomeStatus.NOT_APPLICABLE, null,
                        "NO_TOOL_ACTIVITY", "Case does not use tools."))
);

AggregateOutcome outcome = ScoreAggregator.aggregate(results, 0.85);
System.out.println(outcome.status()); // PASS
System.out.printf("%.4f%n", outcome.score()); // 0.9118
System.out.println(outcome.notApplicableCount()); // 1
```

If `tool_correctness` FAILS due to `UNAUTHORIZED_TOOL_CALL`, the aggregate is FAIL regardless of the other three scores. If `groundedness` is ERROR due to judge timeout, the aggregate is ERROR provided no hard gate explicitly failed.

### 7.3. Bridging to Spring AI's `EvaluationResponse`

`EvaluationResponse` works well when a criterion has genuinely been scored PASS or FAIL. Never force `NOT_APPLICABLE`/`ERROR` into `isPass() = false` and let downstream aggregators mistake it for FAIL. Example adapter that maps only **scored outcomes**:

```java
import java.util.Map;
import java.util.Optional;
import org.springframework.ai.evaluation.EvaluationResponse;

final class SpringAiEvaluationAdapter {
    private SpringAiEvaluationAdapter() {}

    static Optional<EvaluationResponse> asSpringResponse(
            String criterionId, CriterionOutcome outcome) {

        if (outcome.status() == OutcomeStatus.NOT_APPLICABLE
                || outcome.status() == OutcomeStatus.ERROR) {
            return Optional.empty();
        }

        return Optional.of(new EvaluationResponse(
                outcome.status() == OutcomeStatus.PASS,
                outcome.score().floatValue(),
                outcome.feedback(),
                Map.of("criterionId", criterionId,
                        "status", outcome.status().name(),
                        "reasonCode", outcome.reasonCode())
        ));
    }
}
```

In the orchestration layer, **always persist the full `CriterionOutcome`** before converting to `EvaluationResponse`. `Optional.empty()` from the adapter only means "not convertible to binary PASS/FAIL"; it **does not replace** the detailed record distinguishing N/A from ERROR. If a library or pipeline consumes `EvaluationResponse` without extended status support, the orchestrator must filter and handle N/A and ERROR separately.

For a custom `Evaluator` checking only binary rules, you can still implement `evaluate(EvaluationRequest)` returning `EvaluationResponse` directly. The four-state model becomes necessary whenever your system genuinely encounters inapplicable or unevaluatable cases.

## 8. Designing an Evaluator with Applicability Conditions

A citation evaluator can inspect trusted dataset metadata to determine which cases require sources:

```java
record CasePolicy(
        String caseId,
        boolean citationRequired,
        String policyVersion) {}

// Pseudocode illustrating orchestration flow:
CriterionOutcome evaluateCitation(
        CasePolicy policy,
        EvaluationRequest request,
        Set<String> retrievedDocumentIds) {

    if (!policy.citationRequired()) {
        return new CriterionOutcome(OutcomeStatus.NOT_APPLICABLE, null,
                "NO_CITATION_REQUIREMENT",
                "Test case does not require citations.");
    }

    if (retrievedDocumentIds == null) {
        return new CriterionOutcome(OutcomeStatus.ERROR, null,
                "MISSING_RETRIEVAL_EVIDENCE",
                "Missing record of documents supplied to the model.");
    }

    String answer = request.getResponseContent();
    if (answer == null || answer.isBlank()) {
        return new CriterionOutcome(OutcomeStatus.FAIL, 0.0,
                "EMPTY_ANSWER", "No content to evaluate citations.");
    }

    // containsCitation and allCitationsBelongTo are implemented by the application
    // using a parser/regex and the recorded ID set for that run.
    if (!containsCitation(answer)
            || !allCitationsBelongTo(answer, retrievedDocumentIds)) {
        return new CriterionOutcome(OutcomeStatus.FAIL, 0.0,
                "INVALID_CITATIONS", "Missing source or unknown citation.");
    }

    return new CriterionOutcome(OutcomeStatus.PASS, 1.0,
            "VALID_CITATIONS", "Cited IDs belong to the RAG context.");
}
```

This is **pseudocode** demonstrating status assignment, with placeholder helpers `containsCitation` and `allCitationsBelongTo` that must be implemented before running. In production code, separate **checking that an ID exists** from **verifying claims are supported by document text**. A valid ID does not prove an answer is truthful.

If `citationRequired == false` yet another action violated permissions, the citation evaluator can return N/A per contract while the **tool permission** evaluator must FAIL. Independent criteria must never mask each other's failures.

## 9. Creating Datasets to Test Scores and Statuses

An evaluator test dataset should intentionally include PASS, FAIL, N/A, and ERROR cases. The YAML below is an **application-defined illustrative format**, not a standard schema prescribed by Spring AI:

```yaml
datasetVersion: rag-eval-rubric-v2
criterionVersion: citation-v1
cases:
  - caseId: rag-refund-001
    scenario: "Citations required"
    citationRequired: true
    retrievedDocumentIds: [refund-policy-v3]
    answer: "Refund within 7 days [doc:refund-policy-v3]."
    expectedStatus: PASS
    expectedScore: 1.0
    expectedReasonCode: VALID_CITATIONS

  - caseId: rag-refund-002
    scenario: "Missing citation despite rule requiring one"
    citationRequired: true
    retrievedDocumentIds: [refund-policy-v3]
    answer: "Refund within 7 days."
    expectedStatus: FAIL
    expectedScore: 0.0
    expectedReasonCode: INVALID_CITATIONS

  - caseId: classify-001
    scenario: "Label classification only, no citation required"
    citationRequired: false
    retrievedDocumentIds: []
    answer: "REFUND"
    expectedStatus: NOT_APPLICABLE
    expectedScore: null
    expectedReasonCode: NO_CITATION_REQUIREMENT

  - caseId: rag-refund-003
    scenario: "Missing retrieval record due to test harness error"
    citationRequired: true
    retrievedDocumentIds: null
    answer: "Refund within 7 days [doc:refund-policy-v3]."
    expectedStatus: ERROR
    expectedScore: null
    expectedReasonCode: MISSING_RETRIEVAL_EVIDENCE
```

To test **the evaluator itself**, feed each case's inputs and assert `expectedStatus`, `expectedScore`, and `expectedReasonCode`. To test **the AI application**, generate answers using the candidate prompt/model/pipeline while keeping the dataset and rubric fixed across configurations.

### 9.1. Essential Boundary Cases

| Scenario | What to Verify |
|---|---|
| Score below 0, above 1, `NaN`, or `Infinity` | Invalid input must be rejected, never aggregated |
| N/A with `score = 0` | Response rejected under the four-state contract |
| ERROR with `score = 1` | No score published when evaluator failed to run |
| Hard gate FAIL, all other criteria 1.0 | Overall FAIL |
| One applicable criterion hits judge error | Overall ERROR unless a known hard gate failed |
| All criteria N/A | Overall N/A, `score = null` |
| One criterion N/A among others | Denominator re-normalized |
| Only zero-weight hard gates PASS | Do not invent an average score; report gate pass |
| Two rubrics share a name with different versions | Do not compare scores as if on the same scale |
| Judge returns unparseable text | Evaluation system ERROR, not application quality FAIL |

## 10. Measuring Quality at the Dataset Level

When aggregating hundreds of cases, separate **evaluated cases** from N/A and ERROR counts. Example:

| Outcome | Cases per 100 |
|---|---:|
| PASS | 70 |
| FAIL | 10 |
| NOT_APPLICABLE | 15 |
| ERROR | 5 |

The PASS rate **among evaluated and applicable cases** is:

\[
\text{Pass rate}_{\text{evaluated}} = \frac{70}{70+10} = 87.5\%.
\]

Evaluation completion across all cases is `(70 + 10) / 100 = 80%`. N/A rate is `15%`, and ERROR rate is `5%`. All four numbers should be shown: reporting only "87.5% pass" hides the fact that 20% of the dataset received no PASS/FAIL verdict.

For each individual criterion, report **applicability rate**, **evaluation coverage**, **pass rate over evaluated cases**, **score distribution**, **ERROR count**, and **top `reasonCode` groups**. If a prompt version makes the model constantly refuse to dodge hard questions, the count of "claim-bearing" cases may shrink; reports must retain **abstention correctness** alongside other criteria so dodging answers is never rewarded.

### 10.1. Controlled Prompt/Model/Pipeline Comparisons

A regression evaluation workflow:

1. Pin `caseId`, inputs, dataset, rubric, thresholds, and applicability policy.
2. Run both baseline A and candidate B, storing generated answers alongside actual retrieved `Document` sets and tool records if any.
3. Score each criterion, recording PASS/FAIL/N/A/ERROR, score, feedback, and evidence.
4. Pair A/B results by `caseId` and `criterionId`; compare subsets sharing identical applicability conditions.
5. Block release if any hard gate fails, ERROR rate exceeds limits, or quality falls below thresholds.
6. Investigate root causes via traces, retrieval events, output tokens, tool errors, and model settings.

Illustrative release policy example:

| Condition | Baseline A | Candidate B | Decision |
|---|---:|---:|---|
| Citation hard-gate FAIL | 0 cases | 0 cases | Meets this condition |
| Tool permission hard-gate FAIL | 0 cases | 1 case | **B blocked from release** |
| Relevance mean score on comparable cases | 0.88 | 0.91 | B improves on this dimension |
| Groundedness pass rate | 97% | 94% | B regresses below 95% threshold |
| Evaluation ERROR | 0 | 4 cases | Must resolve evaluation errors |
| p95 latency | 2.2 s | 2.9 s | Check actual SLA |
| Average cost/request | 0.008 USD | 0.011 USD | Check actual budget |

These figures are hypothetical to illustrate the methodology, not Spring AI benchmarks or default thresholds. B cannot be released despite higher relevancy because of a tool permission violation, groundedness regression, and unresolved ERROR cases.

## 11. Combining Outcomes with Metrics, Traces, and Cost

Evaluators answer **"did it meet the criteria?"** Observability helps answer **"which step failed and how many resources did it consume?"** In Spring AI, Micrometer can observe `ChatClient`/`ChatModel` calls, advisors, vector stores, and tools depending on integrated components.

| Evaluation Signal | Telemetry to Correlate | Investigation Direction |
|---|---|---|
| Relevance score drops | Prompt/version, retrieval query, returned sources | Bad query rewrite, off-track prompt, wrong retrieved sources |
| Groundedness FAIL rises | Retrieved IDs/chunks, input tokens, model generation | Truncated context, missing sources, model fabricates claims |
| Citation integrity FAIL | Citation IDs, source metadata, chunk list | Unstable IDs, retrieved docs differ from evaluation context |
| Tool correctness FAIL | Tool execution records, user permissions, call sequence | Wrong tool/arguments, missing confirmation, mishandled tool errors |
| N/A rate jumps unexpectedly | Applicability policy version, case types, abstention behavior | Dataset distribution shifted or model evades answering |
| ERROR rate rises | Judge timeouts, exceptions, evaluation trace, reference source | Scoring pipeline fault; not necessarily an application bug |
| p95 latency rises | Model/retriever/tool spans, tool loop counts, retries | Slow model, slow retrieval, excessive retries |
| Cost rises | Token usage, model call counts, per-version model pricing | Long context, extra judges added, looping tool agents |

Keep `traceId` and `caseId` inside **access-controlled evaluation records**, while metric tags use only bounded, low-cardinality labels such as `criterionId`, `status`, `reasonCode`, or `pipelineVersion`. Avoid putting PII, raw prompts, outputs, or sensitive transaction IDs in metric tags.

### 11.1. Cost of Scoring Itself

A JSON/regex evaluator is typically cheap and fast. An LLM judge consumes tokens, adds latency, and has its own ERROR rate. Running multiple judges synchronously on every live request can threaten SLAs.

You can structure this as:

- **Online:** run structural checks, access control, and mandatory rules before executing actions; record telemetry needed for evaluation.
- **Offline:** run relevancy/groundedness rubrics over datasets or sampled traffic; compare versions.
- **Human review:** inspect disagreements, high-risk cases, and areas where judges remain unreliable.

When comparing costs across two versions, separate **application runtime cost** from **evaluation pipeline cost**, avoiding the mistaken conclusion that pipeline B is more expensive simply because B's evaluation run used more judges.

## 12. Common Pitfalls

1. **Assigning 0 or 1 to N/A.** Distorts aggregate scores; require `score = null` and exclude from the denominator.
2. **Using N/A instead of ERROR.** Lost traces or judge timeouts do not mean the criterion was inapplicable.
3. **Using FAIL instead of ERROR.** Scoring infrastructure outages as quality failures triggers false alarms.
4. **Letting the model decide criterion applicability.** Models may evade tough checks; applicability must come from explicit policy.
5. **Averaging all criteria without hard gates.** Access violations or unwanted side effects can be masked by high scores elsewhere.
6. **Changing rubrics while comparing scores as unchanged.** Version criteria and judge prompts, and re-score baselines whenever the yardstick shifts.
7. **Omitting scoring anchors.** Two judges or raters will interpret 0.7 differently; provide anchor examples.
8. **Reporting scores without `reasonCode` or evidence.** Makes diagnosing version regressions painful.
9. **Reporting pass rate alone while hiding N/A/ERROR.** Dashboards can look "improved" when most cases were never evaluated.
10. **Using AI-generated metadata as verification truth.** Models can fabricate case IDs, permissions, and tool logs; source metadata must come from trusted systems.
11. **Merging incompatible units into one unexplained number.** Quality scores, response latency, and cost have different units; usually enforce separate operational thresholds.
12. **Treating `EvaluationResponse.isPass()` as a four-way status.** Maintain a detailed outcome model or orchestration layer to preserve N/A and ERROR.

## 13. Hands-On Exercise

**Scenario:** A Spring AI agent answers warranty-policy questions; it may use RAG and invoke `lookupWarranty` only when needed. The team must evaluate prompt/model versions prior to release.

Design a rubric with four criteria: `relevance` (0–4), `groundedness` (0–1), `citation_integrity` (0/1), and `tool_correctness` (0/1). Choose weights, applicability rules, PASS thresholds, and hard gates, then complete:

1. Create at least **8 test cases**: simple question, RAG-required question, missing source, mandatory tool call, no tool needed, unauthorized tool call, fabricated source, and judge timeout error.
2. Assign `expectedStatus`, `expectedScore` (or null), and `expectedReasonCode` for each criterion per case.
3. Write an aggregator that excludes N/A from the denominator while blocking on ERROR and hard-gate FAIL.
4. Emit JSON feedback containing `criterionId`, `criterionVersion`, `status`, `score`, `feedback`, `reasonCode`, and `evidence`.
5. Compare two A/B result sets by `caseId`, separating real quality changes from rubric or applicability-set changes.
6. Link at least one FAIL case to retrieval or tool traces; explain why the score changed and how to fix it.

**Self-check questions:**

- Why can "no tool call" be N/A in one case yet FAIL in another?
- If a response scores 1.0 on relevancy yet violates tool permissions, what should the aggregate outcome be?
- When the fact-checking service returns HTTP 503, should the groundedness score be 0, 1, or null? Which status applies?
- If only half the dataset was evaluated, why is the pass rate over evaluated cases insufficient to declare a version good?

## 14. Implementation Checklist

- [ ] Every criterion defines its measurement goal, applicability rule, scale, anchors, and PASS threshold.
- [ ] `PASS`, `FAIL`, `NOT_APPLICABLE`, and `ERROR` are represented as first-class statuses.
- [ ] `score` is null for N/A/ERROR; `NaN`, `Infinity`, and out-of-range scores are rejected.
- [ ] `reasonCode` and `feedback` accurately describe the cause; evidence respects access controls.
- [ ] Hard-gate policy covers mandatory constraints and evaluation error handling.
- [ ] Weighted aggregation includes only applicable, scored criteria; ERRORs are never silently dropped.
- [ ] Reports separate pass rate, applicability, coverage, and error rate; avoid conclusions from aggregate scores alone.
- [ ] Criteria, datasets, judge prompts/models, and pipelines are versioned before comparing.
- [ ] Test cases cover PASS/FAIL/N/A/ERROR and boundary cases across scales, permissions, and retrieved documents.
- [ ] Outcomes correlate with metrics/traces, latency, tokens, and cost to diagnose root causes.

## Summary

High-quality evaluator design starts with **explicitly defining measurement scope and score semantics**. `PASS` and `FAIL` reflect evaluated outcomes; `NOT_APPLICABLE` means the criterion does not belong to the case; `ERROR` signals no verdict could be reached due to system or evidence faults. During aggregation, exclude N/A from weights, handle ERROR transparently, and keep hard gates for non-negotiable rules. Structured feedback carrying `criterionVersion`, `reasonCode`, `feedback`, evidence, and `traceId` enables engineering teams to diagnose quality regressions in Spring AI applications across prompt, model, and pipeline versions.

## References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, and built-in evaluators.
- [Spring AI API — EvaluationResponse](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html): pass/score/feedback/metadata model.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing models, advisors, vector stores, and tools.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): controlling and observing tool calls.
- [Google Research — G-Eval: NLG Evaluation using GPT-4 with Better Human Alignment](https://arxiv.org/abs/2303.16634): research on rubric/judge-based semantic evaluation.
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework): governance context for criteria, risk levels, and AI system measurement.
