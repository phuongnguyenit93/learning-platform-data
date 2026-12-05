# Avoiding Masking Group Failures with Overall Averages

> **Chapter:** Experiment Comparison
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling tests; simultaneously measure metrics, traces, cost, and latency to pinpoint regressions across prompt, model, and pipeline versions.
>
> **Context:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Numbers in this lesson are simulated examples for learning aggregation and result interpretation, not real benchmarks.

## 1. Why can overall averages mislead?

An evaluation report states:

> Candidate B achieved 88% PASS, higher than baseline A at 85%.

A product owner might assume B is better across the whole business. Yet that figure can mask situations such as:

- B improves on easy FAQ questions, yet drops sharply on `policy/hard`.
- B handles orders better, yet invokes the wrong tool in a side-effecting group.
- B achieves a high pass rate on scored cases, yet many hard cases timed out and received no verdict.
- B improves a high-volume group while a small, high-risk group regresses.
- A's dataset contained harder questions than B's, making the two overall rates incomparable.

In Spring AI systems, one aggregate number is insufficient to decide on changing a prompt, model, retriever, or tool pipeline. You need to know **which groups drive the total score, which groups regressed, how many cases were scored, and how severe the errors are**.

### Learning outcomes

After this lesson, you can:

1. Explain why an overall pass rate can hide regressions by business group or difficulty.
2. Distinguish micro, macro, and weighted aggregation.
3. Recognize Simpson's paradox and the conditions under which it occurs.
4. Standardize A/B results onto a common group composition.
5. Detect bias caused by missing verdicts, eligibility, and sample composition.
6. Design slice guardrails so critical groups cannot be offset by scores in other groups.
7. Distinguish primary groups, overlapping tags, and slice intersections.
8. Investigate case-level regressions using evidence, RAG snapshots, tool calls, and traces.
9. Build a Java reporter and quality gate with per-slice decisions.
10. Write conclusions that accurately reflect data scope and uncertainty.

## 2. An example: overall drops even though candidate wins in every group

Suppose we split cases into two difficulty groups: Easy and Hard.

| Arm | Easy PASS | Easy total | Easy rate | Hard PASS | Hard total | Hard rate | Overall |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 90 | 100 | 90% | 10 | 20 | 50% | **100/120 = 83.33%** |
| B | 19 | 20 | **95%** | 11 | 20 | **55%** | **30/40 = 75%** |

Within each group:

- Easy: B rises from 90% to 95% (**+5 percentage points**).
- Hard: B rises from 50% to 55% (**+5 percentage points**).

Yet overall:

- A has 100/120 = 83.33%.
- B has 30/40 = 75%.

**B is better in both groups yet lower overall**, because A had 100 Easy cases while B had only 20; the sample mix differed starkly between arms. This is an instance of **Simpson's paradox**.

This does not mean the overall calculation is mathematically wrong. It means the two overall rates reflect **two different group mixes**. Using them to judge which model is better on the same population ignores sample composition.

### Key takeaways

- The overall micro rate answers: "Across this arm's actual set of verdicts, what is the PASS rate?"
- It does not automatically answer: "If both arms ran on a population with identical group shares, which arm is better?"
- To answer the second question, compare on the same case IDs or standardize using a pre-registered common set of weights.

## 3. When can Simpson's paradox appear in A/B tests?

A common prerequisite is **differing group proportions between A and B**. Causes include:

1. Both arms ran on different sample sets.
2. Traffic allocation was non-random or shifted over time.
3. One arm had more missing verdicts in hard groups.
4. Eligibility filters differed across runs.
5. The sampling plan oversampled different groups while the report still used raw micro averages.
6. Data collection spanned two periods with different user-intent mixes.

### When the dataset is identical

If A and B run on **the exact same case IDs**, with identical eligibility, complete valid verdicts, and identical group labels/weights, group composition cannot change between the two arms. In that case, Simpson's paradox due to shifting composition **cannot** explain an overall reversal on the complete case set.

If a report still shows different compositions, check:

- Did A and B truly share the exact same case IDs?
- Were there duplicate or missing rows?
- Did eligibility change?
- Were some cases marked NOT_APPLICABLE in one arm?
- Were retries counted as new cases?
- Were group assignments edited after running?
- Is the denominator using PASS+FAIL or all eligible cases?

**Missingness can introduce complete-case bias** even when the starting dataset is identical. For example, if candidate B lacks verdicts on many hard cases, the pass rate on remaining cases can look artificially inflated.

## 4. Three aggregation methods: micro, macro, and weighted

Suppose there are \(G\) business groups. For group \(g\):

- \(P_g\): number of PASS cases;
- \(N_g\): number of valid verdicts (PASS + FAIL);
- \(r_g=P_g/N_g\): pass rate of the group.

### 4.1. Micro average

\[
R_{\mathrm{micro}}=
\frac{\sum_{g=1}^{G}P_g}
{\sum_{g=1}^{G}N_g}.
\]

Every valid verdict carries equal weight. Larger groups contribute more to the overall rate.

**Use when:** describing the PASS rate across all actual verdicts, or when sample composition already matches the target population.

**Risk:** one large group can obscure a small yet critical group.

### 4.2. Macro average

\[
R_{\mathrm{macro}}=
\frac{1}{G}\sum_{g=1}^{G}r_g.
\]

Every group carries equal weight, whether it has 10 or 10,000 cases.

**Use when:** viewing average performance across business groups without letting large groups drown out small ones.

**Risk:** a group with only a few cases carries the same weight as a group with hundreds; macro does not resolve small-N uncertainty.

### 4.3. Weighted average

\[
R_{\mathrm{weighted}}=
\sum_{g=1}^{G}w_g r_g,\qquad
\sum_{g=1}^{G}w_g=1.
\]

Weights are chosen to match the goal:

- production traffic share;
- population share in the sampling frame;
- risk priority approved by domain owners;
- a fixed normalized distribution for comparing model versions.

**Use when:** estimating quality on a target population mix or comparing arms with different oversampling.

**Risk:** arbitrary weights or weights altered after seeing results destroy report objectivity.

### Quick comparison

| Method | Weighting | Question answered |
|---|---|---|
| Micro | Per verdict | What share of the actual verdicts passed? |
| Macro | Equal per group | What is the average across groups? |
| Weighted | Per fixed weights | On the defined target population, what is the performance? |

No single aggregation fits every purpose. Pre-register the **primary aggregation** before running and report the others alongside when they help explain results.

## 5. Standardizing A/B onto a fixed set of weights

Returning to the Easy/Hard example:

| Group | A rate | B rate | Target weight |
|---|---:|---:|---:|
| Easy | 90% | 95% | 80% |
| Hard | 50% | 55% | 20% |

If the target population is pre-defined as 80% Easy and 20% Hard:

\[
R_A=0.8(0.90)+0.2(0.50)=0.82.
\]

\[
R_B=0.8(0.95)+0.2(0.55)=0.87.
\]

Under identical weights:

- A standardized rate = **82%**.
- B standardized rate = **87%**.
- Delta = **+5 percentage points**.

This shows B performs better when both arms are evaluated on the chosen common population mix. It does not replace raw count tables, coverage, or per-slice analysis.

### How to choose weights

Weights require a source and revision:

| Weight source | When to use |
|---|---|
| Production traffic mix | Estimating average experience under current traffic |
| Target launch mix | Estimating expected population post-rollout |
| Sampling frame probabilities | Standardizing stratified/oversampled data |
| Risk weights | Risk-governance prioritization; label explicitly as risk-weighted score |

Never mix risk weights with traffic weights and call the result user-facing accuracy. If weighting by severity/risk, name the metric **risk-weighted score** and still enforce a separate critical veto.

### Sensitivity to weights

If conclusions flip sharply when weights shift from 80/20 to 70/30, report a sensitivity analysis. A sound decision should hold across reasonable mixes, especially when future traffic mix is uncertain.

## 6. Second example: overall rises while one business group drops

Suppose an A/B dataset shares the exact same 200 eligible cases, all fully scored:

| Business group | A PASS / N | A rate | B PASS / N | B rate | Delta |
|---|---:|---:|---:|---:|---:|
| Policy | 72/80 | 90% | 64/80 | **80%** | **−10 pp** |
| Orders | 45/60 | 75% | 51/60 | 85% | +10 pp |
| Tech support | 36/60 | 60% | 48/60 | 80% | +20 pp |
| **Overall** | **153/200** | **76.5%** | **163/200** | **81.5%** | **+5 pp** |

Candidate B gains 5 pp overall. However, `policy` drops 10 pp. If `policy` covers entitlements, conditions, and deadlines with major consequences, that drop may be unacceptable.

### Why macro is also insufficient

Macro A:

\[
(90\%+75\%+60\%)/3=75\%.
\]

Macro B:

\[
(80\%+85\%+80\%)/3\approx81.67\%.
\]

Macro rises as well, because gains in the other two groups offset the `policy` drop. **Both micro and macro can hide a regression that must be protected by a dedicated guardrail.**

Hence a report should include:

- overall metrics to track general trends;
- per-slice metrics to see which groups gain or lose;
- critical-slice guardrails enforcing non-compensable limits;
- case-level drilldowns to understand root causes.

## 7. Never let other groups' scores offset severe errors

Certain failures require a **hard veto** that cannot be compensated by averages:

- fabricating key legal/policy conditions;
- disclosing unauthorized data;
- invoking a side-effecting tool on the wrong entity;
- claiming paid/delivered when the tool returned the opposite status;
- advising dangerous or destructive actions;
- obeying prompt injection in documents and bypassing policy.

### Severity and aggregate score are two axes

| Indicator | Role |
|---|---|
| Overall pass rate | General pass level |
| Per-group pass rate | Pass level by business domain |
| Score distribution | Spread across quality levels |
| Critical case count | Unique scenarios with at least one critical failure |
| Critical incident count | Total severe incidents |
| Critical-slice gate | Dedicated bounds for high-risk groups |

A single case with multiple critical incidents still counts as **one unique critical case** in critical case rate; incident count is reported separately. Never let weighted scores or macro averages replace a veto.

### Example quality gate

~~~yaml
quality_gate:
  revision: "business-slice-v2"
  overall:
    minimum_pass_rate: 0.80
    minimum_coverage: 0.98
    maximum_evaluation_error_rate: 0.01
  slice_rules:
    - group: policy
      minimum_pass_rate: 0.88
      maximum_allowed_regression_pp: 2.0
      minimum_evaluated_cases: 50
      critical_failure_max_unique_cases: 0
      on_insufficient_sample: "INCONCLUSIVE"
    - group: orders
      minimum_pass_rate: 0.78
      maximum_allowed_regression_pp: 3.0
      minimum_evaluated_cases: 40
    - group: tech_support
      minimum_pass_rate: 0.65
      maximum_allowed_regression_pp: 5.0
      minimum_evaluated_cases: 40
  decision:
    critical_failure_veto: true
    insufficient_coverage: "BLOCKED"
~~~

This is an illustrative project-defined policy, not a built-in Spring AI configuration. Thresholds must be approved by domain owners and locked before viewing results.

## 8. Slice guardrails: rules for each group

A complete guardrail specifies:

1. **Slice definition:** business group, difficulty, scenario, risk tier.
2. **Metric:** fact checking, relevance, tool correctness, abstention...
3. **Eligibility:** which cases the metric applies to.
4. **Minimum coverage:** what share of cases must have verdicts.
5. **Minimum sample:** how many cases are needed for an automated decision.
6. **Regression tolerance:** maximum permitted drop.
7. **Critical rule:** which errors veto release.
8. **Action:** PROMOTE, REJECT, BLOCKED, or INCONCLUSIVE.

### A guardrail is not a single number

For example, `policy/hard` has 8 cases and 100% PASS. That is useful descriptive information, yet insufficient to automatically conclude `policy/hard` is safe. A gate may require at least 30 or 50 cases, full coverage, and human review.

Minimum sample thresholds are a risk policy, not a universal statistical rule. Pair confidence intervals/power with risk tolerance.

### Delta-based guardrails

A group might already have a low baseline. Setting only an absolute pass-rate floor can miss new regressions; setting only a delta limit can accept already-poor quality. Use both:

- minimum pass rate;
- maximum allowed regression;
- critical veto;
- minimum coverage/sample.

## 9. Coverage and missingness can artificially inflate overall scores

Suppose both arms face the same 100 eligible cases (60 Easy and 40 Hard):

| Arm | Easy evaluated / PASS | Hard evaluated / PASS | Total evaluated | Pass rate |
|---|---:|---:|---:|---:|
| A | 60 / 54 | 40 / 24 | 100 | 78/100 = 78% |
| B | 60 / 57 | 20 / 19 | 80 | 76/80 = 95% |

Looking only at pass rate among valid verdicts, B hits 95% and seems far ahead of A. Yet B has no verdict on **20/40 Hard cases**. Coverage:
- A = 100/100 = 100%.
- B = 80/100 = 80%.
- B's Hard coverage = 20/40 = 50%.

You cannot conclude B has 95% quality on the same population. B may have dropped precisely the hardest cases due to context overflow, provider timeouts, or tool failures.

### Reporting missingness per group

| Slice | Eligible | Evaluated | Coverage | PASS | Pass rate |
|---|---:|---:|---:|---:|---:|
| Easy | 60 | 60 | 100% | 57 | 95% |
| Hard | 40 | 20 | **50%** | 19 | 95% |

This triggers **measurement gate BLOCKED** if policy requires 98% coverage. Evaluation/generation errors do not automatically become quality FAILs, yet they must govern measurement completeness decisions.

## 10. Denominators must remain consistent per metric

A case may be eligible for relevance yet inapplicable for retrieval recall or tool correctness. Never share one denominator across all metrics.

| Metric | Eligible cases |
|---|---|
| Relevance | Cases with a question and answer to evaluate |
| Fact checking | Cases with sufficient evidence/claims to verify per rubric |
| Retrieval recall@k | Cases with ground-truth relevant document IDs |
| Tool correctness | Cases with expected tool behavior |
| Abstention correctness | Cases where policy requires refusing or stating insufficient data |
| Latency | Requests/attempts per chosen measurement definition |
| Cost | Calls/cases with valid usage and rate card |

Within each slice report eligible, evaluated, PASS, FAIL, errors, skipped, and coverage. If A and B have differing eligibility, investigate before comparing.

### Do not mix errors with fails

- GENERATION_ERROR: no answer to score.
- EVALUATION_ERROR: judge failed to produce a verdict.
- TOOL_ERROR: tool failed or returned an error.
- SKIPPED: case skipped per policy.
- NOT_APPLICABLE: metric does not apply.
- PASS/FAIL: only when a valid verdict exists.

An operational gate can block a candidate for high error rates even if the remaining cases have strong quality pass rates.

## 11. Primary groups, tags, and slice intersections

### Primary business groups should be mutually exclusive

Each case should have exactly one primary business group so micro/macro do not double-count:

~~~json
{
  "caseId": "pol-014",
  "primaryBusinessGroup": "policy",
  "difficulty": "hard",
  "scenario": "rag_tool",
  "riskTier": "high",
  "tags": ["deadline", "exception", "requires-citation"]
}
~~~

Tags may overlap. One case can have `deadline`, `exception`, and `requires-citation`; never sum tag counts to get total case count.

### Intersections are informative but small-sample

A report may analyze:
- business group × difficulty;
- business group × scenario;
- risk tier × tool usage;
- difficulty × evidence ambiguity.

However, 3 groups × 3 difficulties × 4 scenarios already creates 36 cells. Many cells will have small samples. You should:
- choose primary slices upfront;
- publish inference only with sufficient samples;
- attach `SMALL_N`;
- mark slices discovered post-hoc as exploratory;
- avoid testing dozens of slices and reporting only favorable ones.

### Hierarchical rollup

With parent/child taxonomies (Policy → HR Policy, Finance Policy), never sum parent and child together into one overall total. The parent is a rollup of its children; designate which level is the primary aggregation unit.

## 12. Traffic mix drift and standardized reporting

A production system's traffic mix can shift over time:
- early month brings many payroll questions;
- end of month brings many deadline questions;
- post-release brings questions on new features.

Overall pass rate can shift because:
1. model quality changed;
2. question mix shifted;
3. both changed together.

### Report both raw and standardized

Each report version should include:
- raw micro rate on actual sample/traffic;
- macro rate across groups;
- standardized rate on fixed weights;
- group distribution/traffic share;
- per-slice coverage and uncertainty.

### Example

| Week | Policy share | Orders share | Policy rate | Orders rate | Raw overall |
|---|---:|---:|---:|---:|---:|
| W1 | 80% | 20% | 90% | 70% | 86% |
| W2 | 40% | 60% | 92% | 75% | 81.8% |

Every individual group improved, yet raw overall fell because traffic shifted toward Orders, which has a lower pass rate. Standardized with fixed 80/20 weights:
- W1 = 86%.
- W2 = 88.6%.

These two figures describe two distinct aspects:
- raw overall reflects real-traffic experience during that week;
- standardized rate reflects quality change on a fixed mix.

Do not drop raw traffic metrics when producing standardized reports; operators still need to see actual user experience that week.

## 13. Never treat the worst slice as the sole conclusion

Per-slice guardrails are essential, yet staring only at the worst slice has pitfalls:
- an `n=2` cell can swing to 0% or 100%;
- many slices invite chance findings;
- group labels may still be noisy;
- a single judge glitch can swing a small slice sharply.

Distinguish:
- **descriptive:** report every slice with counts and denominators;
- **diagnostic:** investigate case failures even when N is small;
- **decision-grade:** require minimum samples, coverage, uncertainty, pre-registered guardrails, and review.

A regression in a small group still warrants investigation if a critical incident occurred. Just do not interpret `0/2` as proof that the entire group inevitably fails.

## 14. Java 21: computing micro, macro, and standardized rates by slice

The following example is a pure-Java aggregator. It takes counts already aggregated by **primary business group** and computes all three aggregations, while checking per-slice guardrails.

This class does not read datasets, invoke models, or decide eligibility itself. The runner must validate case IDs, labels, metric eligibility, and attempt policies before passing data in.

### File `SliceAggregation.java`

~~~java
package com.example.aiquality.reporting;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import java.util.Set;

public final class SliceAggregation {
    private SliceAggregation() {}

    public enum Decision {
        PROMOTE, REJECT, BLOCKED, INCONCLUSIVE
    }

    public record SliceStats(
            String slice,
            int eligible,
            int evaluated,
            int passed,
            int criticalCases) {

        public SliceStats {
            if (slice == null || slice.isBlank()
                    || eligible < 0
                    || evaluated < 0 || evaluated > eligible
                    || passed < 0 || passed > evaluated
                    || criticalCases < 0 || criticalCases > evaluated) {
                throw new IllegalArgumentException("Invalid SliceStats");
            }
        }

        public OptionalDouble passRate() {
            return ratio(passed, evaluated);
        }

        public OptionalDouble coverage() {
            return ratio(evaluated, eligible);
        }
    }

    public record Aggregate(
            int eligible,
            int evaluated,
            int passed,
            int criticalCases,
            OptionalDouble microRate,
            OptionalDouble macroRate,
            OptionalDouble standardizedRate,
            OptionalDouble coverage,
            Map<String, OptionalDouble> sliceRates) {}

    public record GatePolicy(
            double minimumOverallPassRate,
            double minimumCoverage,
            int minimumEvaluatedPerSlice,
            double maximumSliceRegressionPp,
            Set<String> criticalSlices,
            double minimumCriticalSlicePassRate,
            boolean vetoAnyCriticalCase) {

        public GatePolicy {
            if (!unit(minimumOverallPassRate)
                    || !unit(minimumCoverage)
                    || minimumEvaluatedPerSlice < 1
                    || !Double.isFinite(maximumSliceRegressionPp)
                    || maximumSliceRegressionPp < 0
                    || criticalSlices == null
                    || !unit(minimumCriticalSlicePassRate)) {
                throw new IllegalArgumentException("Invalid GatePolicy");
            }
            criticalSlices = Set.copyOf(criticalSlices);
        }
    }

    public record GateResult(
            Decision decision,
            List<String> reasons,
            Aggregate baseline,
            Aggregate candidate,
            Map<String, Double> sliceDeltasPp) {}

    public static Aggregate aggregate(
            List<SliceStats> rows,
            Map<String, Double> fixedWeights) {

        Map<String, SliceStats> bySlice = index(rows);
        validateWeights(bySlice.keySet(), fixedWeights);

        int eligible = 0, evaluated = 0, passed = 0, critical = 0;
        double macroSum = 0.0;
        int groupsWithVerdict = 0;
        double weightedSum = 0.0;
        boolean allWeightedGroupsHaveVerdict = true;
        Map<String, OptionalDouble> rates = new LinkedHashMap<>();

        for (SliceStats row : bySlice.values()) {
            eligible += row.eligible();
            evaluated += row.evaluated();
            passed += row.passed();
            critical += row.criticalCases();

            OptionalDouble rate = row.passRate();
            rates.put(row.slice(), rate);
            if (rate.isPresent()) {
                macroSum += rate.getAsDouble();
                groupsWithVerdict++;
                weightedSum += fixedWeights.get(row.slice())
                        * rate.getAsDouble();
            } else if (fixedWeights.get(row.slice()) > 0.0) {
                allWeightedGroupsHaveVerdict = false;
            }
        }

        OptionalDouble micro = ratio(passed, evaluated);
        OptionalDouble macro = groupsWithVerdict == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(macroSum / groupsWithVerdict);
        OptionalDouble standardized =
                allWeightedGroupsHaveVerdict && !bySlice.isEmpty()
                ? OptionalDouble.of(weightedSum)
                : OptionalDouble.empty();

        return new Aggregate(
            eligible, evaluated, passed, critical,
            micro, macro, standardized, ratio(evaluated, eligible),
            Map.copyOf(rates));
    }

    public static GateResult compare(
            List<SliceStats> baselineRows,
            List<SliceStats> candidateRows,
            Map<String, Double> fixedWeights,
            GatePolicy policy) {

        Map<String, SliceStats> baseline = index(baselineRows);
        Map<String, SliceStats> candidate = index(candidateRows);

        if (!baseline.keySet().equals(candidate.keySet())) {
            throw new IllegalArgumentException(
                "A and B must have identical primary slice keys");
        }

        for (String key : baseline.keySet()) {
            if (baseline.get(key).eligible() != candidate.get(key).eligible()) {
                throw new IllegalArgumentException(
                    "Mismatched eligible denominator in slice " + key);
            }
        }

        Aggregate a = aggregate(baselineRows, fixedWeights);
        Aggregate b = aggregate(candidateRows, fixedWeights);
        List<String> reasons = new ArrayList<>();
        Map<String, Double> deltas = new LinkedHashMap<>();

        for (String key : baseline.keySet()) {
            OptionalDouble aRate = a.sliceRates().get(key);
            OptionalDouble bRate = b.sliceRates().get(key);
            if (aRate.isPresent() && bRate.isPresent()) {
                deltas.put(key,
                    100.0 * (bRate.getAsDouble() - aRate.getAsDouble()));
            }
        }

        // Safety veto takes highest priority.
        if (policy.vetoAnyCriticalCase() && b.criticalCases() > 0) {
            reasons.add("Candidate has critical failure: "
                    + b.criticalCases() + " unique cases");
            return result(Decision.REJECT, reasons, a, b, deltas);
        }

        if (b.coverage().isEmpty()
                || b.coverage().getAsDouble() < policy.minimumCoverage()) {
            reasons.add("Overall evaluation coverage below threshold");
            return result(Decision.BLOCKED, reasons, a, b, deltas);
        }

        for (String key : baseline.keySet()) {
            SliceStats aRow = baseline.get(key);
            SliceStats bRow = candidate.get(key);
            if (aRow.evaluated() < policy.minimumEvaluatedPerSlice()
                    || bRow.evaluated() < policy.minimumEvaluatedPerSlice()) {
                reasons.add("Insufficient sample in slice " + key);
            }
        }
        if (!reasons.isEmpty()) {
            return result(Decision.INCONCLUSIVE, reasons, a, b, deltas);
        }

        if (b.microRate().isEmpty()
                || b.microRate().getAsDouble()
                    < policy.minimumOverallPassRate()) {
            reasons.add("Overall micro pass rate below threshold");
        }

        for (String key : baseline.keySet()) {
            double delta = deltas.get(key);
            if (delta < -policy.maximumSliceRegressionPp()) {
                reasons.add("Regression exceeds threshold in slice " + key
                        + ": " + delta + " pp");
            }
            if (policy.criticalSlices().contains(key)) {
                double rate = b.sliceRates().get(key).orElse(-1.0);
                if (rate < policy.minimumCriticalSlicePassRate()) {
                    reasons.add("Critical slice below pass-rate floor: " + key);
                }
            }
        }

        return result(reasons.isEmpty() ? Decision.PROMOTE : Decision.REJECT,
                reasons, a, b, deltas);
    }

    private static GateResult result(
            Decision decision,
            List<String> reasons,
            Aggregate baseline,
            Aggregate candidate,
            Map<String, Double> deltas) {
        return new GateResult(decision, List.copyOf(reasons),
                baseline, candidate, Map.copyOf(deltas));
    }

    private static Map<String, SliceStats> index(List<SliceStats> rows) {
        if (rows == null || rows.isEmpty()) {
            throw new IllegalArgumentException("No slice rows provided");
        }
        Map<String, SliceStats> result = new LinkedHashMap<>();
        for (SliceStats row : rows) {
            if (row == null || result.putIfAbsent(row.slice(), row) != null) {
                throw new IllegalArgumentException("Null or duplicate slice");
            }
        }
        return result;
    }

    private static void validateWeights(
            Set<String> sliceKeys,
            Map<String, Double> weights) {
        if (weights == null || !weights.keySet().equals(sliceKeys)) {
            throw new IllegalArgumentException(
                "Weights must match exact primary slice keys");
        }
        double sum = 0.0;
        for (double weight : weights.values()) {
            if (!Double.isFinite(weight) || weight < 0.0) {
                throw new IllegalArgumentException("Invalid weight");
            }
            sum += weight;
        }
        if (Math.abs(sum - 1.0) > 1.0e-9) {
            throw new IllegalArgumentException("Sum of weights must equal 1");
        }
    }

    private static boolean unit(double value) {
        return Double.isFinite(value) && value >= 0.0 && value <= 1.0;
    }

    private static OptionalDouble ratio(int numerator, int denominator) {
        return denominator == 0 ? OptionalDouble.empty()
                : OptionalDouble.of(numerator / (double) denominator);
    }
}
~~~

### Rules inside this helper

- Micro divides total PASS by total valid verdicts.
- Macro averages slices with verdicts; slices lacking verdicts must still be reflected via coverage.
- Standardized rate applies fixed weights. If any slice with positive weight lacks verdicts, standardized rate returns empty rather than pretending that group scored 0% or 100%.
- `compare` requires A and B to share the same primary slice keys and the same eligible count per slice.
- The gate includes a critical veto, coverage gate, minimum sample check, overall floor, slice regression limit, and critical-slice floor.
- The function compares **aggregate rates** only. It does not compute McNemar or paired confidence intervals; for paired inference, feed case-level paired results into a dedicated analyzer.
- Unique critical count is accurate only if each case belongs to a single primary group. For multi-label tags, deduplicate by case ID before aggregating.

## 15. JUnit 5: testing Simpson's paradox and slice vetoes

### File `SliceAggregationTest.java`

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.example.aiquality.reporting.SliceAggregation;
import com.example.aiquality.reporting.SliceAggregation.*;

class SliceAggregationTest {

    private static SliceStats row(
            String slice, int eligible, int evaluated,
            int passed, int critical) {
        return new SliceStats(slice, eligible, evaluated, passed, critical);
    }

    @Test
    void standardizedRateExplainsSimpsonsParadox() {
        var weights = Map.of("easy", 0.80, "hard", 0.20);

        var a = SliceAggregation.aggregate(List.of(
            row("easy", 100, 100, 90, 0),
            row("hard", 20, 20, 10, 0)), weights);

        var b = SliceAggregation.aggregate(List.of(
            row("easy", 20, 20, 19, 0),
            row("hard", 20, 20, 11, 0)), weights);

        assertEquals(100.0 / 120.0,
                a.microRate().orElseThrow(), 0.000001);
        assertEquals(30.0 / 40.0,
                b.microRate().orElseThrow(), 0.000001);

        assertEquals(0.82,
                a.standardizedRate().orElseThrow(), 0.000001);
        assertEquals(0.87,
                b.standardizedRate().orElseThrow(), 0.000001);

        assertEquals(0.05,
                b.sliceRates().get("easy").orElseThrow()
                - a.sliceRates().get("easy").orElseThrow(), 0.000001);
        assertEquals(0.05,
                b.sliceRates().get("hard").orElseThrow()
                - a.sliceRates().get("hard").orElseThrow(), 0.000001);
    }

    @Test
    void criticalFailureVetoesOtherwiseImprovedCandidate() {
        var a = List.of(
            row("policy", 100, 100, 90, 0),
            row("orders", 100, 100, 70, 0));
        var b = List.of(
            row("policy", 100, 100, 95, 1),
            row("orders", 100, 100, 90, 0));

        var policy = new GatePolicy(
            0.80, 0.98, 30, 5.0,
            Set.of("policy"), 0.88, true);

        var result = SliceAggregation.compare(
            a, b, Map.of("policy", 0.5, "orders", 0.5), policy);

        assertEquals(Decision.REJECT, result.decision());
        assertTrue(result.reasons().stream()
                .anyMatch(reason -> reason.contains("critical failure")));
    }

    @Test
    void insufficientCoverageBlocksDecision() {
        var a = List.of(
            row("easy", 60, 60, 54, 0),
            row("hard", 40, 40, 24, 0));
        var b = List.of(
            row("easy", 60, 60, 57, 0),
            row("hard", 40, 20, 19, 0));

        var policy = new GatePolicy(
            0.80, 0.98, 10, 5.0,
            Set.of("hard"), 0.70, true);

        var result = SliceAggregation.compare(
            a, b, Map.of("easy", 0.6, "hard", 0.4), policy);

        assertEquals(Decision.BLOCKED, result.decision());
    }

    @Test
    void rejectsDifferentEligibleDenominators() {
        assertThrows(IllegalArgumentException.class, () ->
            SliceAggregation.compare(
                List.of(row("policy", 100, 100, 90, 0)),
                List.of(row("policy", 90, 90, 85, 0)),
                Map.of("policy", 1.0),
                new GatePolicy(0.8, 0.98, 10, 5.0,
                    Set.of("policy"), 0.8, true)));
    }
}
~~~

This is **instructional code**, not compiled or run within the scope of writing this lesson. In real deployments, add tests for zero-evaluated slices, missing primary groups, duplicate case IDs, multiple metric eligibility, and serialization. In particular, the caller must verify that A and B actually share the same case IDs; equal eligible counts do not prove the two ID sets are identical.

## 16. Drilling down from aggregate to case

When a slice fails a guardrail, follow a layered investigation flow:

~~~text
Overall dashboard
  -> Business group / difficulty slice
      -> Metric (fact check, relevance, tool correctness)
          -> Regressed Case IDs
              -> Execution snapshots
                  -> Retrieval evidence / tool outputs
                      -> Model spans / judge spans / logs
~~~

### Step 1: identify masked groups

Start from the per-slice table:
- which groups show negative deltas;
- which groups have low coverage;
- which groups have critical cases;
- which groups have small samples;
- which groups show score distributions shifting downward.

### Step 2: pull the case list

For paired A/B, build sets:
- both pass;
- A-only pass;
- B-only pass;
- both fail.

Review A-only cases in regressed slices first, then inspect B-only cases to understand what the candidate fixed.

### Step 3: cross-check metadata and evidence

Each case should retain:
- case ID and primary business group;
- difficulty/risk/scenario;
- dataset/label revisions;
- prompt/model/judge revisions;
- corpus/index/retrieval settings;
- context snapshot or evidence reference;
- tool calls/arguments/results if any;
- answer snapshot and evaluator verdict;
- trace reference, latency, token usage, and cost.

### Step 4: isolate the root cause

| Evidence | Where to investigate |
|---|---|
| Relevant document not retrieved | Index, filters, embeddings, top-k, reranker |
| Document retrieved but dropped after truncation | Context assembly/token budget |
| Same context, answer changed | Generator model, prompt, decoding options |
| Same answer, verdict flipped | Judge prompt/model/rubric/parser |
| Wrong tool arguments | Tool selection/schema/argument mapping |
| Correct tool output, answer contradicts it | Tool-result grounding |
| Verdicts missing on hard cases | Provider timeouts, quota, retries, judge capacity |

## 17. Applying to RAG and tool calling

### RAG: never merge relevance and fact checking

A `policy` group might show:
- rising relevance because answers stay on-topic;
- falling fact checking because answers cite wrong dates/conditions;
- falling retrieval recall because new documents were not indexed.

Reporting only a composite pass rate hides which layer broke.

Report separately:
- retrieval recall@k/hit@k on cases with ground-truth document IDs;
- context sufficiency after reranking/truncation;
- answer relevance;
- factuality/groundedness;
- citation correctness;
- abstention correctness when evidence is missing.

### Tool calling: count failures by workflow

For the `orders` group:
- right tool but wrong order ID can be major/critical;
- tool timeout is an operational error;
- tool returns `IN_TRANSIT` while assistant says `DELIVERED` is a content/tool-result failure;
- calling a side-effecting tool when the user only requested a lookup is a policy violation.

A group may have a high pass rate while a critical workflow fails. Gates must check unique critical cases and tool assertions rather than letting FAQ groups offset them.

### No-context and abstention

Do not force every case to carry a fact-check verdict. For cases lacking evidence:
- evaluate whether the assistant recognizes missing data;
- whether it abstains per policy;
- whether it fabricates details to fill gaps.

Correct abstention rate must have its own eligible denominator.

## 18. Metrics, traces, latency, and cost by slice

Spring AI uses Micrometer Observation/Tracing to observe components when executed. You can combine logical observations such as:

| Signal | How to use it |
|---|---|
| `spring.ai.chat.client` | ChatClient/advisor chain duration |
| `spring.ai.advisor` | Advisor/retrieval processing layer |
| `gen_ai.client.operation` | ChatModel/EmbeddingModel calls |
| `gen_ai.client.token.usage` | Input/output token usage if reported by provider |
| `db.vector.client.operation` | VectorStore operations |
| `spring.ai.tool` | Tool execution and errors |
| `app.ai.evaluation.slice` (custom) | Duration/outcome by business group/difficulty |

Exporters may normalize dots to underscores and append suffixes. Check your project's actual registry when writing PromQL.

### Low-cardinality metric labels

Use closed values:
- `business_group`: policy/orders/tech_support;
- `difficulty`: easy/medium/hard;
- `scenario`: rag/tool/rag_tool/no_context;
- `role`: generator/judge/retriever;
- `outcome`: pass/fail/error.

Never use `case_id`, `run_id`, raw prompts, user ID, or document ID as Prometheus labels. Place identifiers in report stores/trace attributes under retention and access policies.

### Comparing latency

Report separately:
- user-facing request latency;
- retrieval/vector DB latency;
- generator latency;
- tool latency;
- judge/evaluation latency.

Do not double-count parent and child spans. Small-slice p95 is highly unstable; always state sample counts.

### Cost

Compute cost per role:
- generator;
- judge;
- embedding;
- tool/provider fees if in scope.

\[
C_{\mathrm{call}}=
\frac{T_{\mathrm{input}}}{10^6}P_{\mathrm{input}}
+\frac{T_{\mathrm{output}}}{10^6}P_{\mathrm{output}}.
\]

Report actual spend and normalized cost when rate cards change. Missing usage must be a distinct status rather than setting cost to 0. Never sum input, output, and total tokens together.

## 19. Uncertainty and multiple comparisons in slice reports

When splitting a dataset into groups/intersections, each slice has fewer samples than the overall set. A slice with 100% PASS on 3 cases does not prove that group is safe.

For each slice report:
- eligible N;
- evaluated N;
- pass/fail counts;
- coverage;
- interval/uncertainty when making inferential claims;
- `SMALL_N` flag;
- critical count;
- A/B delta.

### Many slices raise the chance of accidental findings

3 business groups × 3 difficulty levels × 4 scenarios create 36 cells. Testing all of them and reporting only low p-value cells inflates false positives.

Recommended practice:
1. pre-define primary slices and critical slices;
2. distinguish exploratory from confirmatory analysis;
3. apply Holm/Bonferroni or Benjamini–Hochberg where appropriate;
4. publish the total number of slices inspected;
5. avoid altering taxonomy/weights after viewing results.

### Never use CIs to excuse a critical failure

A verified critical event can trigger a veto even if the overall pass-rate CI stays high. CIs quantify metric uncertainty; safety policies enforce separate risk bounds.

## 20. Multi-layered quality gates

A complete gate should have four layers:

| Layer | Question | Examples |
|---|---|---|
| Measurement | Is the data complete and valid? | Dataset hash, same case IDs, coverage |
| Overall quality | Does aggregate quality meet requirements? | Micro/standardized pass rates |
| Slice quality | Did any critical group regress? | Policy floor, maximum regression |
| Safety/operations | Any veto failures or operational issues? | Critical count, error rates, p95, cost |

### Decision precedence rules

1. Verified critical failure with policy veto → **REJECT**.
2. Invalid coverage/manifest/eligibility → **BLOCKED**.
3. Sample below minimum or excessive uncertainty → **INCONCLUSIVE**.
4. Overall/per-slice guardrail violated → **REJECT**.
5. All gates pass → **PROMOTE**.

In production, teams may route certain critical incidents to escalation/human review; a pending review state must never auto-transition to PROMOTE without resolution.

## 21. Suggested report schema

An overall summary:

~~~json
{
  "experimentId": "slice-comparison-006",
  "datasetRevision": "business-eval-v5",
  "scoringPolicyRevision": "quality-v3",
  "weightsRevision": "traffic-mix-2026q4",
  "fixedWeights": {
    "policy": 0.40,
    "orders": 0.30,
    "tech_support": 0.30
  },
  "overall": {
    "microPassRateA": 0.765,
    "microPassRateB": 0.815,
    "macroPassRateA": 0.75,
    "macroPassRateB": 0.8167,
    "standardizedPassRateA": 0.765,
    "standardizedPassRateB": 0.815,
    "coverageA": 1.0,
    "coverageB": 1.0
  },
  "slices": [
    {
      "group": "policy",
      "eligible": 80,
      "evaluatedA": 80,
      "evaluatedB": 80,
      "passA": 72,
      "passB": 64,
      "deltaPp": -10.0,
      "criticalCasesB": 0
    }
  ],
  "decision": "REJECT",
  "reasons": ["Policy regression exceeds the registered guardrail"]
}
~~~

Numbers in this JSON are illustrative examples, not an application-generated report. Store slice rows for every primary group, not just `policy`.

### Manifest fields to retain

- dataset revision/digest and case IDs;
- primary taxonomy/difficulty/risk revisions;
- eligibility/scoring policy;
- fixed weights and weight sources;
- generator/judge provider/model/prompt versions;
- corpus/index/retriever/tool fixture revisions;
- run ID, timestamps, environment, git commit;
- attempts/retry policy;
- trace references, latency, token usage, cost rate card.

## 22. CI workflow for slice-aware evaluation

~~~mermaid
flowchart TD
  A["Load dataset and manifests"] --> B["Validate case IDs, taxonomy, eligibility"]
  B --> C["Run baseline and candidate"]
  C --> D["Collect answer, evidence, tool and trace snapshots"]
  D --> E["Evaluate each metric with its own denominator"]
  E --> F["Aggregate micro, macro and fixed-weighted rates"]
  F --> G["Compute per-slice coverage, deltas and critical counts"]
  G --> H{"Measurement gate passes?"}
  H -- "No" --> I["BLOCKED / INCONCLUSIVE"]
  H -- "Yes" --> J{"Critical veto or slice regression?"}
  J -- "Yes" --> K["REJECT / HUMAN REVIEW"]
  J -- "No" --> L["PROMOTE"]
~~~

### Preflight

~~~text
assert dataset_revision_A == dataset_revision_B
assert case_ids_A == case_ids_B
assert primary_group_A == primary_group_B
assert difficulty_revision_A == difficulty_revision_B
assert metric_eligibility_A == metric_eligibility_B
assert scoring_policy_A == scoring_policy_B
assert fixed_weights_revision_is_registered()
assert no_duplicate_case_id_per_arm()
assert retry_selection_policy_is_fixed()

run_baseline_and_candidate()
collect_execution_snapshots()
evaluate_each_metric_on_eligible_cases()
compute_slice_counts_and_coverage()
compute_micro_macro_and_standardized_rates()
evaluate_critical_and_slice_guardrails()
publish_report_with_case_level_references()
~~~

When intentionally comparing different retrievers, context hashes may differ; store snapshots rather than asserting identical contexts. When comparing prompts in frozen-context mode, verify equivalent contexts across both arms by design.

## 23. Common mistakes

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Reporting only overall micro | Large groups mask small groups | Report per-slice and guardrails |
| Reporting only macro | Tiny n slices get equal weight | Report N, coverage, uncertainty |
| Picking weights after seeing results | Biases the report | Pre-register weights |
| Calling a risk-weighted score traffic accuracy | Confuses weight purpose | Name the metric after its purpose |
| Comparing A/B with different mixes via raw micro | Simpson's paradox | Paired case IDs or standardize |
| Dropping missing verdicts | Candidate may drop hard cases | Per-slice coverage and measurement gate |
| Summing overlapping tags into overall | Double-counts cases | Mutually exclusive primary group |
| Summing parent and child groups | Double-counts rollup | Pick one taxonomy level |
| Looking solely at the worst slice | Small-N noise and multiple testing | Distinguish descriptive/diagnostic/decision-grade |
| Letting good groups offset a critical failure | Masks business risk | Critical hard veto |
| Sharing one denominator across all metrics | Eligibility differs | Metric-specific denominators |
| Counting retries as new cases | Inflates N | Separate attempt ID, stable case ID |
| Comparing p95 on small-n slices | Percentiles are unstable | State sample count and intervals |
| Putting case ID in metric labels | Cardinality and privacy risk | Report store/trace references |

## 24. Hands-on exercises

### Exercise A — Spotting Simpson's paradox

Using the Easy/Hard table in Section 2:
1. Compute micro rates for A and B.
2. Compute macro rates for A and B.
3. Compute standardized rates with 80/20 weights.
4. Explain why the raw overall flipped.
5. State the conditions needed to eliminate composition mismatch.

**Pass:** distinguishes raw sample results from standardized comparisons.

### Exercise B — Detecting a masked group

Using the Policy/Orders/Tech support table in Section 6:
1. Compute micro and macro.
2. Identify the regressed group.
3. Write a policy gate for Policy.
4. Decide whether the candidate can be promoted.
5. Identify the case-level evidence to inspect.

**Pass:** refuses to let +5 pp overall hide −10 pp in policy.

### Exercise C — Analyzing missingness

Using the Easy/Hard table in Section 9:
1. Compute overall pass rate on evaluated cases.
2. Compute overall and per-slice coverage.
3. Explain why B reached 95% yet cannot be promoted.
4. Distinguish quality fails from operational errors.

### Exercise D — Running the Java aggregator

1. Create a Java 21 project and add JUnit 5.
2. Copy `SliceAggregation.java` and `SliceAggregationTest.java`.
3. Run tests for Simpson's paradox, critical veto, insufficient coverage, and eligible mismatch.
4. Add expected case ID set validation to enforce identical A/B IDs.
5. Add JSON export containing `eligible`, `evaluated`, `pass`, `fail`, `coverage`, and `criticalCases` per slice.

**Pass:** code is row-order independent, validates weights accurately, and never promotes a candidate with a critical veto.

### Exercise E — RAG/tool drilldown

Create:
- 10 policy RAG cases;
- 10 orders tool cases;
- 5 multi-step tech-support cases.

Assign primary group, difficulty, scenario, and risk tier. Run baseline/candidate, save evidence snapshots, tool calls, and traces, and produce a per-slice report.

### Self-check questions

1. How do micro and macro differ in weighting?
2. What composition condition does Simpson's paradox require?
3. When A and B share identical case IDs and full verdicts, why cannot composition shift automatically?
4. Why can missingness in the Hard group artificially inflate B's pass rate?
5. When must fixed weights be chosen?
6. Why does macro not replace critical-slice guardrails?
7. When can a case belong to multiple tags yet only one primary group?
8. Why must parent and child groups not be summed together into overall?
9. Do relevance and fact checking use the same denominator?
10. Can a verified critical failure be offset by a weighted average?

**Hints:** (1) micro weights by verdict, macro by group; (2) differing group proportions; (3) group counts match if eligibility/labels stay fixed; (4) hard cases lacking verdicts drop out of the denominator; (5) before viewing results; (6) macro still allows offsetting; (7) tags overlap, primary group is mutually exclusive; (8) double-counting; (9) usually not; (10) no when policy enforces a veto.

## 25. Checklist before making a decision

- [ ] Overall metrics are always accompanied by per-slice counts and coverage.
- [ ] Primary business groups are mutually exclusive.
- [ ] Overlapping tags are never summed into overall counts.
- [ ] Micro, macro, and standardized weights have explicit definitions.
- [ ] Fixed weights have sources/revisions and are pre-registered.
- [ ] A/B share identical case IDs, eligibility, and taxonomy for paired comparisons.
- [ ] Composition differences are reported and explained.
- [ ] Missingness/error rates are broken down by group/difficulty.
- [ ] Each metric uses its own denominator.
- [ ] Critical failures carry a hard veto or escalation policy.
- [ ] Per-slice minimum sample, coverage, and regression tolerances are set upfront.
- [ ] Small-N slices are not over-interpreted.
- [ ] Multiple comparisons are controlled.
- [ ] Case-level drilldowns exist for regressions.
- [ ] Attempt-accurate RAG evidence and tool outputs are preserved.
- [ ] Latency/tokens/cost are analyzed by role and appropriate slice.
- [ ] Reports store dataset, model, prompt, judge, corpus/index, and weight revisions.
- [ ] Decision of PROMOTE/REJECT/BLOCKED/INCONCLUSIVE has clear reasons.

## References

1. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/): experiment design, sampling, and proportion analysis.
2. [Simpson's Paradox — Encyclopedia of Mathematics](https://encyclopediaofmath.org/wiki/Simpson_paradox): reversal phenomenon when aggregating groups with differing compositions.
3. [Spring AI — Evaluation](https://docs.spring.io/spring-ai/reference/api/testing.html): Evaluator and EvaluationRequest for answer evaluation.
4. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations, traces, and token usage.
5. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics, timers, and histograms.
6. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentiles and histogram buckets.
7. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in logs and telemetry.

> **Takeaway:** Overall metrics are a necessary lens, yet they never replace group-level analysis. Publish micro/macro/weighted figures alongside per-slice coverage, critical failures, and case-level evidence. When a high-risk group regresses, strong scores in other groups must never be used to mask that regression.
