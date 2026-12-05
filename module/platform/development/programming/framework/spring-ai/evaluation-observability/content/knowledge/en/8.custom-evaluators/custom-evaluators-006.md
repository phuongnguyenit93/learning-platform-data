# Setting Per-Criterion Thresholds and Result Aggregation Rules

> **Chapter:** Custom Evaluators  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality with datasets, relevancy, fact checking, RAG and tool-calling testing; combining metrics, traces, cost, and latency to detect quality degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **measured score**, **per-criterion pass threshold**, **per-case aggregate threshold**, and **dataset-level release gates**.
2. Design thresholds for relevancy, factual groundedness, citations, JSON contracts, tool policies, and operational metrics aligned with each metric's true semantics.
3. Use labeled datasets to calibrate thresholds; recognize risks of arbitrary thresholds, distribution shift, and yardstick drift between versions.
4. Write aggregation code supporting weights, *hard gates*, `NOT_APPLICABLE`, and `ERROR` policies.
5. Compare prompt/model/pipeline versions via reports broken down by criterion, data slices, p95 latency, cost, and traces.

## 1. Four Decision Levels to Keep Separate

A single RAG evaluation turn might score `0.9` on relevancy, `0.92` on groundedness, `1` on citation, and not applicable on tool policy. The question "pass or fail?" yields different answers depending on policy. Separate four levels:

| Level | Decision | Example |
|---|---|---|
| **Raw measured score** | Evaluator outputs a level or metric | `relevanceScore = 0.90` |
| **Per-criterion threshold** | Does the score meet that specific requirement? | Relevancy requires at least `0.80`; groundedness requires at least `0.95` |
| **Per-case aggregation** | Does the case pass the aggregate threshold and all hard gates? | Overall ≥ `0.85`, with zero citation or tool-permission violations |
| **Release-level gate** | Does the candidate satisfy the whole dataset and SLA? | ≥ 95% groundedness pass rate; 0 tool permission violations; p95 ≤ 3 seconds |

All thresholds in this lesson are **illustrative values** for a hypothetical application. Spring AI does not enforce default values like `0.8` for relevancy or `0.95` for groundedness; product teams must derive thresholds from rubrics, real data, and risk tolerance.

### 1.1. Thresholds Do Not Replace Score Semantics

`EvaluationResponse` in Spring AI exposes `isPass()`, `getScore()`, `getFeedback()`, and `getMetadata()`. Different evaluators attach different meanings to scores:

- A binary JSON or citation checker: `0` means violation, `1` means contract satisfied.
- A 0–4 relevancy rubric: must be **explicitly normalized** if placed on a 0–1 scale.
- Groundedness by ratio of supported claims: `0.9` can mean 9/10 claims were supported, **if** that is how the scorer is defined.
- An LLM judge returning only PASS/FAIL: never arbitrarily interpret `score = 1` as "100% probability the response is true."
- `p95 latency` or cost measured in seconds, USD, or tokens: never merge directly into a 0–1 quality score.

**Before setting a threshold, verify what the score actually measures, its range, which direction is better, and how reliable it is.** Never invent semantics just because a method is named `getScore()`.

## 2. Designing a Threshold Policy Table

Suppose an order-support assistant answers via RAG and occasionally calls tools. A policy can be structured as:

| Criterion | How Measured | Per-Case Threshold | Mandatory? | When Not Applicable |
|---|---|---|---|---|
| `relevance` | 0–4 rubric, normalized to `[0, 1]` | ≥ `0.80` | Soft | No content response to evaluate per rubric |
| `groundedness` | Ratio of supported claims or calibrated judge | ≥ `0.95` | Soft or hard gate depending on risk | No claims requiring fact checking per policy |
| `citation_contract` | All cited IDs match sources | = `1` | **Hard gate** when citations required | Case does not require sources and makes no citation-bearing claims |
| `json_contract` | Valid parse/schema/enums | = `1` | **Hard gate** when consumer expects JSON | Case intentionally allows free-form text |
| `tool_permission` | No unauthorized/unconfirmed tool executions | = `1` | **Hard gate** | Zero tool calls and scenario requires no tools |
| `unsupported_claim_rate` | Unsupported claims / total evaluated claims | ≤ `0.05` | Per policy | No claims to compute a ratio |
| `p95_latency` | 95th percentile across many requests | ≤ `3.0 seconds` at dataset level | Release gate | N/A only when test run explicitly declares no SLA |
| `cost_per_request` | Cost computed from tokens and unit prices | ≤ per-request budget or dataset average | Release gate | Report measurement error when unmeasurable; never default to PASS |

Note: `tool_permission` is N/A only when runtime confirms zero tool activity and policy requires no tools. If an unauthorized tool call occurred, it **FAILS**, even if the user never asked for that action.

### 2.1. Two-Sided Threshold Directions

For some scores, **higher is better**:

\[
\operatorname{pass}_{\text{high}}(s,t) \iff s \ge t.
\]

For example, relevancy `0.86` against threshold `0.80` ⇒ PASS.

For error rates, latency, and cost, **lower is better**:

\[
\operatorname{pass}_{\text{low}}(x,t) \iff x \le t.
\]

For example, unsupported claim rate `0.07` with maximum threshold `0.05` ⇒ FAIL. Never hardcode a single `>=` operator for every metric. Proper directionality prevents "the more errors, the better" bugs.

**Do not sum quality scores and latency as though they share units.** If you want a multi-objective optimization target, normalize and justify the objective function; for release gates, separate SLA/cost thresholds are far easier to reason about.

### 2.2. Per-Case Thresholds Differ from Dataset-Level Thresholds

For example, `groundedness >= 0.95` is the condition for **one case** to PASS that criterion. Requiring "at least 96% of cases PASS groundedness" is a **release-level condition**.

Given 200 applicable groundedness cases—190 PASS, 7 FAIL, and 3 ERROR:

\[
\text{Pass rate (evaluated)} = \frac{190}{190+7}\approx96.45\%.
\]

Yet coverage is only:

\[
\text{Evaluation coverage} = \frac{190+7}{200}=98.5\%.
\]

If the release policy demands `100%` coverage on mandatory criteria, the candidate **fails the gate** even though the evaluated pass rate exceeded 96%. Those 3 ERROR cases must be resolved or covered by an authorized exception policy.

## 3. Choosing Thresholds from Labeled Datasets Instead of Guesswork

Suppose a groundedness checker emits scores in 0–1. Before locking a threshold, the team needs a set of responses labeled by domain experts as "sufficiently grounded" or "insufficiently grounded."

### 3.1. Tabulating Outcomes Across Candidate Thresholds

An illustrative dataset of 100 responses contains **60 confirmed-good responses** and **40 confirmed-bad responses**. Results as the threshold shifts:

| PASS Threshold | TP | FP | FN | TN | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| ≥ 0.70 | 58 | 12 | 2 | 28 | 82.86% | 96.67% |
| ≥ 0.80 | 54 | 6 | 6 | 34 | 90.00% | 90.00% |
| ≥ 0.90 | 45 | 2 | 15 | 38 | 95.74% | 75.00% |

Here **positive** means **the response genuinely meets the criterion**:

- **TP (true positive):** genuinely good response and evaluator scores PASS.
- **FP (false positive):** bad response yet evaluator scores PASS.
- **FN (false negative):** genuinely good response yet evaluator scores FAIL.
- **TN (true negative):** bad response and evaluator scores FAIL.

\[
\operatorname{Precision}=\frac{TP}{TP+FP},\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

Raising the threshold reduces **false accepts of poor responses** (FP) while increasing **false rejections of good responses** (FN). For legal policy or financial figures, accepting a bad answer can be far riskier; for casual Q&A assistants, the balance may differ.

These figures are **illustrative assumptions**. They do not prove `0.90` is right for every judge. Always tune thresholds on real, reliably labeled data reflecting actual production usage.

### 3.2. Threshold Calibration Workflow

1. **Write the rubric first:** define what qualifies as good relevancy, grounded claims, required abstentions, and unacceptable business errors.
2. **Prepare representative data:** stratify by question type, length, language, sufficient/insufficient evidence, tool actions, and hallucination-prone prompts.
3. **Create ground-truth labels:** have multiple raters score difficult subsets, resolve disagreements, and retain explanatory examples.
4. **Run a pinned evaluator:** record `criterionVersion`, judge prompt/model version, raw output, and score.
5. **Sweep candidate thresholds:** compute confusion matrices, precision/recall, false-accepts, and false-rejects; never rely only on average score.
6. **Pick thresholds by error cost:** authorization violations, fabricated sources, or wrong transactions may demand strict hard gates.
7. **Validate on a holdout set:** confirm the chosen threshold generalizes to data not used for threshold tuning.
8. **Version the policy:** freeze thresholds before running prompt A/B tests; monitor as real-world data evolves.

Never blindly pick the highest threshold "to be safe": with an uncalibrated judge score, an overly high threshold severely suppresses valid answers without guaranteeing bad answers are caught.

### 3.3. What If an Evaluator Only Returns Binary Values?

For a JSON Schema validator, `score∈{0,1}`, so a threshold of `1` means "all mandatory constraints pass." Setting `0.8` on a binary score creates no finer quality tier.

For built-in `RelevancyEvaluator` or `FactCheckingEvaluator`, verify the documentation/API and scoring behavior of **your exact version**: if it only returns binary outcomes, do not treat that score as a calibrated continuous scale. When graded scoring is needed, build a dedicated judge/rubric with structured outputs, check score bounds, and validate against human labels.

**Do not confuse a model's self-reported `confidence` with the actual probability that its answer is correct.** Model-generated confidence fields can be heavily miscalibrated; validate calibration on labeled data before basing thresholds on them.

## 4. Choosing an Aggregation Strategy

Common aggregation policies:

| Policy | Decision Rule | Best Suited For | Risk |
|---|---|---|---|
| **AND / all pass** | Every mandatory criterion PASSES | Strict contracts, transaction tests | One minor failure blocks everything |
| **Weighted mean** | Weighted sum exceeds threshold | Multiple soft quality dimensions | High score on one masks failure on another |
| **Minimum floor** | Every dimension clears its own floor | Preventing any single dimension from collapsing | Requires tuning sensible floors per dimension |
| **Hard gate + weighted mean** | Mandatory gates pass, then evaluate soft scores | Real-world RAG/tool calling | Requires careful handling of N/A and ERROR |
| **Lexicographic** | Compare safety/permissions first, then quality, then latency/cost | Risk-prioritized systems | Cannot be arbitrarily collapsed into one number |
| **Pareto comparison** | Do not trade off unacceptable regression on another dimension | Strategic A/B analysis | May yield no single clear winner |

For a Spring AI application combining RAG and tool calling, a clear choice is:

- **Hard gates:** tool permissions, mandatory JSON contracts, non-fabricated citations when required.
- **Scored dimensions:** relevancy, groundedness, completeness, clarity where clear scales exist.
- **Operational limits:** p95 latency, error rate, and cost within SLA/budget.

This is an **example policy**; operations teams may decide groundedness should also be a hard gate for high-risk applications.

## 5. Aggregate Formula and Not-Applicable Data

Given criteria `i`, weights `w_i >= 0`, and normalized scores `s_i∈[0,1]`, include only the set `A` of criteria that were evaluated and **applicable**:

\[
S=\frac{\sum_{i\in A}w_i s_i}{\sum_{i\in A} w_i},\quad
\sum_{i\in A}w_i>0.
\]

If a criterion is **NOT_APPLICABLE**, omit its weight from both numerator and denominator. If a criterion is **ERROR**, never silently treat it as N/A to compute a score; enforce an explicit evaluation-error policy. If no criteria remain applicable, the aggregate score is **undefined**, neither 0 nor 1.

### 5.1. Example: RAG Without Tools

| Criterion | Weight | Score | Per-Criterion Verdict |
|---|---:|---:|---|
| Relevance | 0.30 | 0.88 | PASS (threshold ≥ 0.80) |
| Groundedness | 0.35 | 0.97 | PASS (threshold ≥ 0.95) |
| Citation integrity | 0.20 | 1.00 | PASS (hard gate) |
| Tool permission | 0.15 | null | NOT_APPLICABLE |

\[
S=\frac{0.30(0.88)+0.35(0.97)+0.20(1.0)}
{0.30+0.35+0.20}
=\frac{0.8035}{0.85}
\approx 0.9453.
\]

If the aggregate threshold is `0.90`, the case PASSES. Treating N/A as 0 drops the score to `0.8035` and falsely rejects a case that needed no tools.

### 5.2. Why Must Hard Gates Be Evaluated Separately?

Change citation to FAIL `0`, keeping all other dimensions unchanged. The weighted mean drops to:

\[
S=\frac{0.30(0.88)+0.35(0.97)+0.20(0)}{0.85}
\approx 0.710.
\]

Even if the weighted mean cleared the threshold, the case **must still FAIL** if citation is a hard gate. For `tool_permission`, an unauthorized `cancelOrder` call cannot be compensated by high relevancy.

### 5.3. Handling Concurrent Hard-Gate FAIL and ERROR

A practical aggregation order:

1. Record **all criterion outcomes** and unexecuted evaluators without short-circuiting telemetry on the first error.
2. If any **hard gate FAILED** → overall `FAIL`, code `HARD_GATE_FAILED`.
3. If no hard gate failed, but a **mandatory criterion has ERROR** → overall `ERROR`, code `INCOMPLETE_EVALUATION`.
4. If all criteria are `NOT_APPLICABLE` → overall `NOT_APPLICABLE`, `score = null`.
5. If only zero-weight hard gates exist and all PASS → overall `PASS` for gates, **no average score generated**.
6. If scored criteria exist → compute weighted mean over evaluated scores; determine overall verdict using aggregate threshold and any floors required by policy.

`NOT_APPLICABLE` means the criterion **is outside policy scope**; `ERROR` means **it should have been evaluated but failed to run**. An evaluator skipped due to budget optimization is not automatically N/A either: pipelines should track a separate `NOT_RUN` status or scheduling record.

### 5.4. Minimum Floors per Dimension

Using weighted mean alone introduces a flaw: relevancy `0.99`, clarity `0.99`, and groundedness `0.30` can still yield a high total if groundedness has a small weight.

Mitigations:

- Set `groundedness >= 0.75` as a **minimum floor** per case even if its weight is only 0.20.
- Or designate groundedness as a **hard gate** if misinformation risk is too high.
- Keep the weighted score threshold to reflect overall quality once floors and gates pass.

Per-criterion thresholds should carry clear meaning. Do not make every soft-criterion `FAIL` an absolute blocker if policy intentionally allows trade-offs; conversely, never allow hard gates to be offset by an average.

## 6. Java Implementation: Threshold & Aggregation Decision Engine

Below is a standalone Java 17+ utility consuming normalized evaluation measurements and cleanly separating **scoring** from **threshold evaluation**. It can be invoked by a coordinator after running Spring AI `Evaluator` instances and custom RAG/tool rules.

### 6.1. Policy and Measurement Model

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ThresholdAggregator {

    private ThresholdAggregator() {}

    public enum Direction {
        AT_LEAST, AT_MOST
    }

    // MEASURED means a valid score exists, prior to PASS/FAIL verdict.
    public enum MeasureState {
        MEASURED, NOT_APPLICABLE, ERROR
    }

    public enum Verdict {
        PASS, FAIL, NOT_APPLICABLE, ERROR
    }

    public record CriterionPolicy(
            String criterionId,
            Direction direction,
            double threshold,
            double weight,
            boolean hardGate) {

        public CriterionPolicy {
            if (criterionId == null || criterionId.isBlank()) {
                throw new IllegalArgumentException("Missing criterionId");
            }
            Objects.requireNonNull(direction);
            if (!Double.isFinite(threshold)
                    || threshold < 0 || threshold > 1) {
                throw new IllegalArgumentException("threshold must be in [0,1]");
            }
            if (!Double.isFinite(weight) || weight < 0) {
                throw new IllegalArgumentException("Invalid weight");
            }
            if (weight == 0 && !hardGate) {
                throw new IllegalArgumentException(
                        "Only hard gates may have weight = 0");
            }
        }
    }

    public record Measurement(
            String criterionId,
            MeasureState state,
            Double score,
            String reasonCode) {

        public Measurement {
            if (criterionId == null || criterionId.isBlank()) {
                throw new IllegalArgumentException("Missing criterionId");
            }
            Objects.requireNonNull(state);
            Objects.requireNonNull(reasonCode);
            if (state == MeasureState.MEASURED) {
                if (score == null || !Double.isFinite(score)
                        || score < 0 || score > 1) {
                    throw new IllegalArgumentException(
                            "MEASURED must have score in [0,1]");
                }
            }
            else if (score != null) {
                throw new IllegalArgumentException(
                        "NOT_APPLICABLE and ERROR must have score = null");
            }
        }
    }

    public record CriterionVerdict(
            String criterionId,
            Verdict verdict,
            Double score,
            String reasonCode) {}

    public record CaseVerdict(
            Verdict verdict,
            Double overallScore,
            String reasonCode,
            List<CriterionVerdict> criteria) {}

    public static CaseVerdict evaluate(
            List<CriterionPolicy> policies,
            List<Measurement> measurements,
            double overallThreshold) {

        Objects.requireNonNull(policies);
        Objects.requireNonNull(measurements);
        if (!Double.isFinite(overallThreshold)
                || overallThreshold < 0 || overallThreshold > 1) {
            throw new IllegalArgumentException(
                    "overallThreshold must be in [0,1]");
        }

        Set<String> policyIds = new HashSet<>();
        for (CriterionPolicy policy : policies) {
            if (!policyIds.add(policy.criterionId())) {
                throw new IllegalArgumentException("Duplicate criterion policy");
            }
        }

        Map<String, Measurement> byId = new HashMap<>();
        for (Measurement measurement : measurements) {
            if (byId.putIfAbsent(
                    measurement.criterionId(), measurement) != null) {
                throw new IllegalArgumentException("Duplicate measurement");
            }
        }
        if (!policyIds.containsAll(byId.keySet())) {
            throw new IllegalArgumentException(
                    "Measurement contains undeclared criterionId");
        }

        List<CriterionVerdict> details = new ArrayList<>();
        boolean anyHardGateFailed = false;
        boolean anyError = false;
        int measuredCount = 0;
        double weightedSum = 0.0;
        double totalWeight = 0.0;

        for (CriterionPolicy policy : policies) {
            Measurement measurement = byId.get(policy.criterionId());

            if (measurement == null
                    || measurement.state() == MeasureState.ERROR) {
                details.add(new CriterionVerdict(
                        policy.criterionId(), Verdict.ERROR, null,
                        measurement == null
                                ? "MISSING_MEASUREMENT"
                                : measurement.reasonCode()));
                anyError = true;
                continue;
            }

            if (measurement.state() == MeasureState.NOT_APPLICABLE) {
                details.add(new CriterionVerdict(
                        policy.criterionId(), Verdict.NOT_APPLICABLE,
                        null, measurement.reasonCode()));
                continue;
            }

            double score = measurement.score();
            boolean pass = policy.direction() == Direction.AT_LEAST
                    ? score >= policy.threshold()
                    : score <= policy.threshold();

            details.add(new CriterionVerdict(
                    policy.criterionId(),
                    pass ? Verdict.PASS : Verdict.FAIL,
                    score,
                    pass ? "THRESHOLD_MET" : "CRITERION_THRESHOLD_FAILED"));

            measuredCount++;
            if (!pass && policy.hardGate()) {
                anyHardGateFailed = true;
            }

            if (policy.weight() > 0) {
                // Convert LOW-is-better error rate to utility 1 - score.
                // Only valid for rates normalized in [0,1].
                double utility = policy.direction() == Direction.AT_LEAST
                        ? score : 1.0 - score;
                weightedSum += policy.weight() * utility;
                totalWeight += policy.weight();
            }
        }

        List<CriterionVerdict> immutableDetails = List.copyOf(details);

        if (anyHardGateFailed) {
            return new CaseVerdict(
                    Verdict.FAIL, null, "HARD_GATE_FAILED", immutableDetails);
        }
        if (anyError) {
            return new CaseVerdict(
                    Verdict.ERROR, null, "INCOMPLETE_EVALUATION",
                    immutableDetails);
        }
        if (measuredCount == 0) {
            return new CaseVerdict(
                    Verdict.NOT_APPLICABLE, null, "NO_APPLICABLE_CRITERIA",
                    immutableDetails);
        }
        if (totalWeight == 0) {
            return new CaseVerdict(
                    Verdict.PASS, null, "ONLY_GATES_PASSED",
                    immutableDetails);
        }

        double overallScore = weightedSum / totalWeight;
        boolean overallPass = overallScore >= overallThreshold;
        return new CaseVerdict(
                overallPass ? Verdict.PASS : Verdict.FAIL,
                overallScore,
                overallPass ? "OVERALL_THRESHOLD_MET"
                            : "OVERALL_THRESHOLD_FAILED",
                immutableDetails);
    }
}
```

**Why not sum `AT_MOST` scores directly?** An `unsupported_claim_rate = 0.02` is **good**, yet adding `0.02` directly into a weighted mean (where higher is better) drags the total down as if quality were poor. In the code above, `AT_MOST` criteria convert to **utility score = `1 - score`** before weighting; this is appropriate for rates normalized in `[0,1]`. Any transformation must be documented in the rubric version. For latency in milliseconds or cost in USD, never apply `1 - x`; enforce separate operational thresholds or design a utility function with explicit units and semantics.

The code enforces these invariants:

- Every `MEASURED` item must have a finite score in `[0,1]`; `NaN`, `Infinity`, and out-of-range scores are rejected.
- `NOT_APPLICABLE` and `ERROR` carry `score = null`.
- Missing measurement for a declared criterion results in overall `ERROR`; never silently drop criteria.
- Any hard-gate FAIL produces overall FAIL; no hard-gate FAIL with any ERROR produces overall ERROR.
- N/A contributes nothing. When only zero-weight gates remain and all PASS, overall verdict is PASS with `score = null`.
- A positively weighted `AT_MOST` criterion contributes `1 - score` only when the score is a `[0,1]` ratio where that transform makes sense. In production, declare transformations explicitly; operational-unit metrics are verified in separate release gates.

### 6.2. Configuring Policies and Evaluating a RAG Case

```java
import java.util.List;
import static ThresholdAggregator.Direction.AT_LEAST;
import static ThresholdAggregator.MeasureState.MEASURED;
import static ThresholdAggregator.MeasureState.NOT_APPLICABLE;

var policies = List.of(
        new ThresholdAggregator.CriterionPolicy(
                "relevance", AT_LEAST, 0.80, 0.30, false),
        new ThresholdAggregator.CriterionPolicy(
                "groundedness", AT_LEAST, 0.95, 0.35, false),
        new ThresholdAggregator.CriterionPolicy(
                "citation_contract", AT_LEAST, 1.00, 0.20, true),
        new ThresholdAggregator.CriterionPolicy(
                "tool_permission", AT_LEAST, 1.00, 0.15, true)
);

var measurements = List.of(
        new ThresholdAggregator.Measurement(
                "relevance", MEASURED, 0.88, "RUBRIC_SCORE"),
        new ThresholdAggregator.Measurement(
                "groundedness", MEASURED, 0.97, "CLAIMS_SUPPORTED"),
        new ThresholdAggregator.Measurement(
                "citation_contract", MEASURED, 1.00, "VALID_CITATIONS"),
        new ThresholdAggregator.Measurement(
                "tool_permission", NOT_APPLICABLE, null, "NO_TOOL_ACTIVITY")
);

var result = ThresholdAggregator.evaluate(
        policies, measurements, 0.90);

System.out.println(result.verdict());      // PASS
System.out.println(result.overallScore()); // approx. 0.9453
System.out.println(result.criteria().size()); // 4
```

`measurements` must come from actual evaluators. The tool check may emit N/A only when policy and runtime prove the case neither required nor called any tools. Never let the model emit `NO_TOOL_ACTIVITY` to bypass permission checks.

### 6.3. Bridging with Spring AI `Evaluator`

When `RelevancyEvaluator`, `FactCheckingEvaluator`, or a custom `Evaluator` returns an `EvaluationResponse`, the orchestration layer can capture both score and execution faults:

```java
import org.springframework.ai.evaluation.Evaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

static ThresholdAggregator.Measurement evaluateSpring(
        String criterionId, Evaluator evaluator, EvaluationRequest request) {
    try {
        EvaluationResponse response = evaluator.evaluate(request);
        if (response == null) {
            return new ThresholdAggregator.Measurement(
                    criterionId, ThresholdAggregator.MeasureState.ERROR,
                    null, "JUDGE_NO_RESPONSE");
        }

        double score = response.getScore();
        if (!Double.isFinite(score) || score < 0 || score > 1) {
            return new ThresholdAggregator.Measurement(
                    criterionId, ThresholdAggregator.MeasureState.ERROR,
                    null, "INVALID_SCORE");
        }
        return new ThresholdAggregator.Measurement(
                criterionId, ThresholdAggregator.MeasureState.MEASURED,
                score, response.isPass()
                        ? "EVALUATOR_PASS" : "EVALUATOR_FAIL");
    }
    catch (RuntimeException exception) {
        // Log exception/trace details to an access-controlled sink.
        return new ThresholdAggregator.Measurement(
                criterionId, ThresholdAggregator.MeasureState.ERROR,
                null, "EVALUATOR_ERROR");
    }
}
```

This is an **illustrative adapter**, not a built-in Spring AI feature. It fits only when the evaluator returns a meaningful `score` in `[0,1]` aligned with `CriterionPolicy`'s threshold. If an evaluator returns binary results only or uses a different convention for `score`, use `isPass()` as the primary verdict or write an adapter mapping to a calibrated scale. **Never arbitrarily apply a `0.8` threshold to a score with unclear semantics.** You can retain `isPass()` in raw results to catch inconsistent threshold configurations.

## 7. Testing Aggregation Rules

### 7.1. Required Unit Test Scenarios

| Scenario | Expected Outcome |
|---|---|
| Relevancy `0.88`, groundedness `0.97`, citation PASS, tool N/A | Overall PASS at threshold 0.90 |
| Citation `0`, high relevancy/groundedness | Overall FAIL due to hard gate |
| Unauthorized tool executed | `tool_permission` FAIL; overall FAIL even with high potential aggregate |
| Groundedness ERROR due to judge timeout | Overall ERROR when no hard gate failed |
| Citation N/A per policy, remaining criteria scored | Exclude citation weight from denominator |
| All criteria N/A | Overall N/A, `overallScore = null` |
| Only zero-weight hard gates and all pass | Overall PASS, no `overallScore` generated |
| Criterion missing measurement data | Overall ERROR with `MISSING_MEASUREMENT` |
| Measurement contains `NaN`, Infinity, negative, or > 1 score | Reject input |
| Same `criterionId` appears twice | Reject policy/measurement |
| Threshold `0.8`, score equals `0.8` | PASS when rule uses `>=` |
| An `AT_MOST` error rate exceeds max | Criterion FAIL; blocks if hard gate |

### 7.2. JUnit 5 Example for Hard Gates and ERROR

```java
import static org.junit.jupiter.api.Assertions.*;
import static ThresholdAggregator.Direction.AT_LEAST;
import static ThresholdAggregator.MeasureState.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class ThresholdAggregatorTest {
    private final List<ThresholdAggregator.CriterionPolicy> policy =
            List.of(
                    new ThresholdAggregator.CriterionPolicy(
                            "relevance", AT_LEAST, .80, .60, false),
                    new ThresholdAggregator.CriterionPolicy(
                            "citation", AT_LEAST, 1.0, .40, true)
            );

    @Test
    void hardGateFailureBlocksEvenHighRelevance() {
        var measurements = List.of(
                new ThresholdAggregator.Measurement(
                        "relevance", MEASURED, 1.0, "OK"),
                new ThresholdAggregator.Measurement(
                        "citation", MEASURED, 0.0, "UNKNOWN_SOURCE")
        );

        var outcome = ThresholdAggregator.evaluate(
                policy, measurements, .50);
        assertEquals(ThresholdAggregator.Verdict.FAIL, outcome.verdict());
        assertEquals("HARD_GATE_FAILED", outcome.reasonCode());
        assertNull(outcome.overallScore());
    }

    @Test
    void judgeTimeoutIsNotAZeroScore() {
        var measurements = List.of(
                new ThresholdAggregator.Measurement(
                        "relevance", ERROR, null, "JUDGE_TIMEOUT"),
                new ThresholdAggregator.Measurement(
                        "citation", MEASURED, 1.0, "VALID_CITATION")
        );

        var outcome = ThresholdAggregator.evaluate(
                policy, measurements, .80);
        assertEquals(ThresholdAggregator.Verdict.ERROR, outcome.verdict());
        assertNull(outcome.overallScore());
    }
}
```

This is a tutorial example not yet executed against a specific project environment. In real integrations, combine unit tests using non-model stub evaluators, data-capture tests, and regression suites running against your project's exact Spring AI dependency version.

## 8. Release-Level Aggregation Rules

A per-case PASS verdict alone is not enough to approve a release. Release gates must inspect **the full outcome distribution**, whether evaluation coverage is complete, and rare but severe incidents.

Example hypothetical release policy configuration:

```yaml
releasePolicyVersion: support-ai-release-v2
datasetVersion: support-rag-v7
criterionVersions:
  relevance: relevance-v3
  groundedness: groundedness-v2
  citation_contract: citation-v1
  tool_permission: tool-policy-v2

casePolicy:
  overallScoreAtLeast: 0.90
  hardGates: [citation_contract, tool_permission]

datasetGates:
  relevancePassRateAtLeast: 0.92
  groundednessPassRateAtLeast: 0.95
  citationPassRateAtLeast: 0.99
  permissionViolationsAllowed: 0
  mandatoryEvaluationCoverageAtLeast: 1.00
  p95LatencyMsAtMost: 3000
  averageApplicationCostUsdAtMost: 0.01
```

This is an **illustrative configuration schema**, not a file format supported out-of-the-box by Spring AI. Applications must load configuration, validate it, and enforce release decisions from actual data.

### 8.1. PASS Rate Must Use the Exact Denominator

For one criterion:

- `PASS = 180`
- `FAIL = 10`
- `NOT_APPLICABLE = 5`
- `ERROR = 5`

Total 200 cases. Then:

\[
\text{PassRate}_{\text{evaluated}}=
\frac{180}{180+10} \approx 94.74\%.
\]

Evaluated coverage among genuinely **applicable** cases:

\[
\text{Coverage}_{\text{applicable}} =
\frac{180+10}{180+10+5} \approx 97.44\%.
\]

Dataset-wide N/A rate is `5/200 = 2.5%`. Reporting only `"94.74% PASS"` without reporting `5 ERROR` and `5 N/A` can mislead operators about evidence completeness.

**Do not fold N/A into the PASS/FAIL denominator** when N/A is permitted by policy; equally, do not silently omit ERROR cases from coverage checks.

### 8.2. Macro Average vs. Micro Average

When datasets have imbalanced slices (e.g., 900 simple questions and 100 sensitive tool cases), a dataset-wide pass rate can mask failures in smaller slices:

- **Micro average:** total PASS divided by total evaluated cases. Large slices dominate.
- **Macro average:** compute pass rate per slice, then average across slices (when slices are equally important).
- **Worst-slice floor:** require every critical slice to stay above a floor, e.g., zero violations on tool cancellation.

No single averaging style fits every product. Always state the case set, slice grouping, denominator, and weights. On slices with very few samples, percentages fluctuate sharply; report raw case counts and uncertainty alongside percentages.

### 8.3. p95 Latency Must Be Computed Across Many Requests

**p95 is not the latency of a single request.** Given `n` latency measurements sorted ascending, one standard calculation is the *nearest-rank percentile*:

\[
\operatorname{p95} = x_{\lceil 0.95n\rceil},
\]

where `x_k` is the `k`-th element of the 1-indexed sorted sequence. Monitoring tools may use alternative quantile/histogram estimators; align on time window, request set, methodology, and whether timeouts are excluded or included per policy.

For example, with 100 requests, if the 95th sorted measurement is 2.8 seconds, p95 is 2.8 seconds. You cannot infer p95 = 2.8 from a single model response. Sample counts, error rates, and latency distributions across versions are also required to spot bottlenecks.

### 8.4. Cost and Latency Must Separate Application Flow from Evaluation Flow

If a custom evaluator invokes an LLM-as-a-judge on every request, quality checks add tokens, cost, and latency. Distinguish:

| Scope | Metrics to Report |
|---|---|
| **User-serving application** | p50/p95 latency, input/output tokens, model cost, tool loop counts, retrieval latency |
| **Evaluation pipeline** | Judge call count, judge tokens/cost, judge p95 latency, error rate |
| **Dataset release gate** | Per-criterion pass rate/coverage, hard-gate violations, SLA/cost per policy |

Never compare two versions as if A is cheaper than B when A's evaluation ran 1 judge and B's ran 3 judges. Keep measurement conditions equivalent or report both costs separately.

## 9. Tracking Thresholds and Outcomes via Metrics and Traces

Spring AI provides Micrometer-based observability for components such as `ChatClient`, `ChatModel`, advisors, vector stores, and tools (depending on integration, version, and provider). Evaluation outcomes are business data **collected and labeled by the application itself**—writing an `Evaluator` does not automatically generate a release dashboard.

An evaluation record may include:

```json
{
  "runId": "eval-run-017",
  "caseId": "refund-case-031",
  "datasetVersion": "support-rag-v7",
  "criterionId": "groundedness",
  "criterionVersion": "groundedness-v2",
  "score": 0.91,
  "threshold": 0.95,
  "status": "FAIL",
  "reasonCode": "CRITERION_THRESHOLD_FAILED",
  "feedback": "One claim is not supported by sources.",
  "promptVersion": "refund-prompt-v8",
  "modelVersion": "model-c",
  "pipelineVersion": "rag-v6",
  "traceId": "trace-example",
  "evaluationError": null
}
```

In practice, `traceId` and `caseId` must link to the exact execution run. Store raw outputs, retrieved documents, and tool arguments in an access-controlled storage system; **avoid putting PII, user text, or high-cardinality transaction IDs into metric tags**. Metric tags fit low-cardinality dimensions such as `criterionId`, `status`, `reasonCode`, and controlled versions.

| Signal | Observability Source | Investigation Direction |
|---|---|---|
| Relevancy drops below threshold after prompt change | Query rewrite, prompt version, model output | New prompt drifts off-topic or drops requirements |
| Groundedness drops while retrieval recall holds | Retrieved chunks entering prompt, model version, token budget | Generation adds claims, context truncated |
| Citation hard-gate FAIL rises | Source/chunk ID mapping, retrieval traces, cited text | Inconsistent IDs, model cites unknown documents |
| Tool permission gate FAIL | Tool execution record, auth context, confirmation and sequence | Tool called with wrong permissions/flow |
| ERROR rises while pass rate stays flat | Judge timeouts, rate limits, snapshot capture errors | Evaluation infrastructure unstable |
| p95 rises above SLA | Model, retriever, tool spans, retry counts | Changed top-k, bloated context, tool loops |
| Average cost rises | Token usage, call counts, model price snapshot | Pricier new model, extra chunks, synchronous judge |

When a metric drops below threshold, inspect **the exact cases that transitioned** from PASS to FAIL or N/A/ERROR rather than only average charts. Group by `promptVersion`, `modelVersion`, `pipelineVersion`, and `datasetVersion`, then trace affected cases back via `traceId`.

## 10. Selecting Release Thresholds and Keeping Comparisons Fair

A workflow for evaluating candidate B against baseline A:

1. **Freeze dataset and yardstick**: keep `caseId`, RAG/tool snapshots, criteria, rubrics, thresholds, and judge versions identical for A and B.
2. **Run both versions** on the exact same case set, isolating configuration variables where possible.
3. **Compute per-criterion results** and critical slices (tools, no-source, multi-language, difficult queries).
4. **Apply hard gates**: permissions, fabricated sources, and mandatory structural constraints cannot be offset by soft scores.
5. **Check coverage and judge errors**; never conclude B is better when many cases went unevaluated.
6. **Compare p95, error rate, and cost** under equivalent measurement conditions.
7. **Inspect case/trace diffs**, record root causes, and decide whether to adjust prompt, retriever, tool schema, or model.

Hypothetical report example:

| Metric over 200 cases | A | B | Assessment |
|---|---:|---:|---|
| Relevance pass rate | 93% | 96% | B is better |
| Groundedness pass rate | 97% | 94% | B drops below 95% release threshold |
| Citation violation | 1 | 0 | B improves |
| Tool permission violation | 0 | 1 | **B blocked by hard gate** |
| Evaluation ERROR cases | 0 | 3 | B lacks full coverage |
| p95 application latency | 2.3 s | 3.1 s | B breaches 3.0 s SLA |
| Application cost/request | 0.008 USD | 0.012 USD | B exceeds 0.010 USD budget |

Candidate B improved relevancy yet remains **ineligible for release** under this hypothetical policy: groundedness regressed, a tool permission violation occurred, p95 and cost exceeded limits, and ERROR cases remain. That is why a single aggregate quality score cannot replace multi-condition release decisions.

### 10.1. Do Not Tune Thresholds on the Same Dataset Used to Claim Success

Repeatedly lowering thresholds until candidate B passes on a test suite is a form of **policy overfitting to the dataset**. Separate calibration sets, holdout validation sets, and version-controlled regression suites. Whenever a new question class arrives or data sources shift, re-verify threshold suitability; if thresholds change, re-score the baseline under the new policy for a fair comparison.

### 10.2. Scenarios Requiring Slice-Level Interpretation

- **Strong average yet weak tool slice:** never let a majority of simple questions hide failures on state-changing actions.
- **Strong relevancy yet weak groundedness:** inspect retrieval and generation separately to distinguish missing sources from speculation.
- **No evidence cases:** if policy mandates refusal, score abstention; never treat zero claims as automatic PASS on all criteria.
- **Data drift:** question, document, or policy distributions shifted; report slice breakdowns and update datasets.
- **Judge drift:** changing judge model/prompt alters the measuring stick; recalibrate on ground-truth labels before concluding application quality changed.

## 11. Threshold Mistakes to Avoid

1. **Using one threshold across all criteria.** Relevancy, false-claim rates, latency, and cost differ in scale and direction.
2. **Assuming scores are probabilities.** A 0–1 rubric does not prove `0.8 = 80% accuracy`.
3. **Treating a binary PASS/FAIL judge's score as a continuous scale.** Scales must be defined and calibrated.
4. **Treating N/A as 0 or 1.** Distorts denominators and totals for out-of-scope cases.
5. **Hiding ERROR from release conditions.** Scoring-infra faults prevent quality conclusions.
6. **Allowing hard gates to be averaged away.** An unauthorized action still FAILS regardless of high soft scores.
7. **Skipping calibration/holdout splits.** Tuning thresholds on one dataset produces overly optimistic estimates.
8. **Looking only at averages while ignoring bad cases and risk slices.** Track worst-slice metrics and concrete failure counts.
9. **Failing to pin criterion/judge/dataset versions.** A/B runs may be measured on two different yardsticks.
10. **Mixing latency or cost into unitless quality scores.** Enforce separate release gates.
11. **Taking p95 from a single request.** Percentiles require sample sets and explicit definitions.
12. **Omitting `reasonCode` and traces.** Leaves you unable to tell retrieval, generation, tool, and judge errors apart.

## 12. Hands-On Practice Exercise

**Scenario:** A Spring AI assistant advises on warranty policies using RAG and calls `lookupOrder` when checking order status. The team wants to ship prompt B over A while preserving accuracy and response time.

**Requirements:**

1. Design three scored rubrics: `relevance` 0–4, `groundedness` 0–1, `citation_contract` 0/1. Define normalized scores, per-criterion thresholds, and one hard gate.
2. Define `tool_permission` as a hard gate that becomes N/A when a case requires no tool and runtime records zero tool calls.
3. Create at least **12 cases**: normal case, no-source case, hard question, fabricated source, missing citation, mandatory tool call, unauthorized tool call, judge error, and missing retrieval capture.
4. Choose thresholds using labeled data; test at least three relevancy thresholds and compute TP, FP, FN, TN, precision, and recall.
5. Use `ThresholdAggregator` to evaluate each case, testing N/A, ERROR, and hard-gate FAIL cases.
6. Aggregate across the dataset: per-criterion pass rate, coverage, error count, data slices, p95 latency, and cost.
7. Run an A/B comparison on the identical yardstick; log the top three regressions with `caseId`, `criterionVersion`, `reasonCode`, and `traceId`.
8. Justify the release decision using hard gates, coverage, per-dimension scores, and SLAs.

**Self-check questions:**

- Why can a groundedness score of `0.90` PASS in one application yet FAIL in another?
- Why must an `UNKNOWN_SOURCE` block release when citation is a hard gate, even if relevancy is `1.0`?
- If 90% of cases PASS and 10% are evaluator ERROR, what else must the report state besides pass rate?
- Why should `unsupported_claim_rate` and relevancy not be summed directly with the same formula?
- If you raise a threshold from `0.8` to `0.9`, what must you do to compare A and B fairly?

## 13. Implementation Checklist

- [ ] Every criterion has a name, score definition, higher/lower-is-better direction, threshold, and rubric version.
- [ ] Thresholds are calibrated on labeled data and verified on a holdout set.
- [ ] Per-case thresholds, aggregate thresholds, and dataset-level release gates are kept distinct.
- [ ] Score conversions across scales are applied only with explicit transformations.
- [ ] `NOT_APPLICABLE`, `ERROR`, and unexecuted cases are represented transparently.
- [ ] Every hard gate is evaluated independently and never masked by averages.
- [ ] Per-criterion outcomes record `reasonCode`, feedback, evidence, and versions.
- [ ] Reports include pass rate, coverage, error rate, and high-risk slices.
- [ ] SLAs and cost are measured with exact units, samples, and time windows; p95 is a percentile over a request set.
- [ ] A/B runs share identical datasets, rubrics, and judge versions—or baselines were re-scored.
- [ ] Trace and case IDs exist to drill down whenever quality gates FAIL or operational metrics breach thresholds.

## Summary

Setting thresholds is a decision about **the quality bar and risk tolerance an application accepts**, not an arbitrary tweak to a number emitted by an evaluator. With Spring AI, understand the semantics of every `EvaluationResponse`, calibrate against labeled data, set per-criterion thresholds, and aggregate with an explicit policy covering hard gates, weighted scores, N/A, ERROR, and release gates. Reporting by criterion, slice, and version alongside metrics, traces, cost, and latency shows teams exactly where a candidate truly improved and why a release must be blocked.

## References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, relevancy, and fact checking.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing models, `ChatClient`, advisors, vector stores, and tools.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool behavior, arguments, and execution lifecycle.
- [Spring AI — EvaluationResponse API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html): pass, score, feedback, and metadata model.
- [Google — Rules of Machine Learning](https://developers.google.com/machine-learning/guides/rules-of-ml): evaluating metrics, complexity, and iterating ML systems.
- [scikit-learn — Precision/Recall](https://scikit-learn.org/stable/auto_examples/model_selection/plot_precision_recall.html): precision/recall trade-offs when choosing thresholds.
- [Micrometer — Documentation](https://docs.micrometer.io/): metrics, histograms, percentiles, traces, and observations in Java.
