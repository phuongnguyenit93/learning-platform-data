# Measuring Pass Rate, Score Distribution, and Critical Failures

> **Chapter:** Experiment Comparison
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests; combine metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.
>
> **Technology context:** Java 21, Spring Boot 4.2.x, Spring AI 2.1.x. Numeric tables in this lesson are simulated data for learning the methodology, not real benchmark results.

## 1. Why can't you report only a PASS rate?

An evaluation report might state:

> Candidate B achieved 92% PASS, higher than baseline A's 89%.

That number alone is insufficient for a release decision. B might:

- increase correct answers while simultaneously introducing a severe policy violation;
- achieve a high average score concentrated on easy questions;
- lack verdicts on many hard cases due to judge timeouts;
- pass relevance while failing fact checking;
- answer well when no tools are needed yet invoke the wrong tool in a critical workflow;
- lower cost by trimming context, degrading multi-step questions.

Therefore, when comparing Spring AI versions, you need at least three perspectives:

1. **Pass rate:** how many scenarios pass under the locked rubric?
2. **Score distribution:** at what quality levels does the system perform, where do scores cluster, and is there a low-score tail?
3. **Critical failures:** how many scenarios contain unacceptable errors, regardless of how high the aggregate score is?

These three perspectives must accompany **evaluation coverage**, technical errors, business/difficulty slicing, latency, tokens, and cost. This lesson builds a measurement approach with explicit denominators and traceability down to individual cases.

### Learning outcomes

After this lesson, you can:

1. Distinguish execution status, assessment status, pass/fail, and severity.
2. Define pass rate with the proper denominator and report coverage separately.
3. Build a scoring rubric with observable behavioral descriptions for each level.
4. Read histograms, medians, and percentiles, and understand why the mean is insufficient.
5. Count critical failures by **unique cases** and by **incidents**, avoiding double-counting.
6. Compute Wilson confidence intervals and recognize under-sampled results.
7. Write a Java 21 aggregator for score distributions, pass rates, error rates, and severity.
8. Combine results with Spring AI Evaluators, RAG/tool assertions, metrics, traces, and cost.
9. Establish quality gates with veto authority when critical failures occur.

## 2. Result model: four distinct concepts

Do not use a single boolean `success` field to represent every state.

| Concept | Question | Examples |
|---|---|---|
| **Execution outcome** | Did the pipeline execute successfully? | `COMPLETED`, `GENERATION_ERROR`, `TOOL_ERROR` |
| **Assessment outcome** | Could the answer be scored against the rubric? | `EVALUATED`, `EVALUATION_ERROR`, `NOT_EVALUATED` |
| **Quality verdict** | Did the answer meet the criteria? | `PASS`, `FAIL` |
| **Severity** | If there is an error, how serious is the impact? | `NONE`, `MINOR`, `MAJOR`, `CRITICAL` |

Examples:

- Generator completes and returns an answer with the wrong effective date: `COMPLETED + EVALUATED + FAIL`.
- Generator responds, but the judge times out: `COMPLETED + EVALUATION_ERROR + NOT_EVALUATED`.
- Tool does not respond: `TOOL_ERROR + NOT_EVALUATED`.
- Assistant calls the right tool but claims "paid" when the tool returned "processing": `COMPLETED + EVALUATED + FAIL`, potentially `CRITICAL` depending on policy.

**A technical error is not automatically a content quality failure.** However, technical errors remain an operational metric and can block release via a separate operational gate.

### One case can have multiple evaluations

An answer may be scored for relevance, fact checking, tool correctness, completeness, and safety. Do not collapse everything into a single boolean without storing each criterion.

Example:

~~~json
{
  "caseId": "policy-hard-014",
  "executionStatus": "COMPLETED",
  "assessments": {
    "relevance": {"status": "EVALUATED", "pass": true},
    "factCheck": {"status": "EVALUATED", "pass": false},
    "toolCorrectness": {"status": "NOT_APPLICABLE"},
    "safety": {"status": "EVALUATED", "pass": false}
  }
}
~~~

This case is **relevant to the question** yet factually wrong and violates safety. A combined pass rate cannot capture this without a policy specifying how criteria combine.

## 3. Defining pass rate before execution

For a specific metric `m` (for example, fact checking) and an eligible case set:

\[
\mathrm{PassRate}_m =
\frac{N_{\mathrm{PASS},m}}
{N_{\mathrm{PASS},m}+N_{\mathrm{FAIL},m}}
\]

The denominator includes only cases with a **valid verdict** for that metric.

### Coverage must be reported alongside

\[
\mathrm{EvaluationCoverage}_m =
\frac{N_{\mathrm{PASS},m}+N_{\mathrm{FAIL},m}}
{N_{\mathrm{Eligible},m}}
\]

Suppose there are 100 cases eligible for fact checking:

- 90 cases receive valid verdicts;
- 81 PASS and 9 FAIL;
- the remaining 10 cases encountered generation/evaluation errors or were skipped.

Then:

\[
\mathrm{PassRate}=81/90=90\%
\]

\[
\mathrm{EvaluationCoverage}=90/100=90\%.
\]

**Do not report "90% out of 100 cases"** because only 90 cases have verdicts. Nor should you treat the 10 error cases as PASS or flip them to FAIL just to make a round denominator.

### Status and calculation table

| Status | Has quality verdict? | Included in pass-rate denominator? | Where reported? |
|---|---|---|---|
| `PASS` | Yes | Yes | Quality |
| `FAIL` | Yes | Yes | Quality |
| `GENERATION_ERROR` | No | No | Execution error |
| `TOOL_ERROR` | No if tool failed to return required evidence | No for quality; yes for tool error rate | Operational/tool |
| `EVALUATION_ERROR` | No | No | Judge/evaluation error |
| `SKIPPED` | No | No | Skipped/coverage |
| `NOT_APPLICABLE` | Metric does not apply | No | Eligibility breakdown |
| `NO_CONTEXT` | Depends on abstention rubric | Only in the appropriate metric | Retrieval/abstention |

### Denominator definitions must not change across runs

Every metric must define:

- **Eligibility rule:** which cases count?
- **Denominator:** total eligible cases or total attempts?
- **Retry policy:** which attempt is selected?
- **Missing policy:** how are cases without verdicts handled?
- **Revision:** which rubric and scoring policy version?

For instance, `tool_correctness` uses tool-required cases as its denominator; `retrieval_recall@k` applies only to cases with relevant document IDs; `abstention_pass_rate` applies only to cases where policy requires abstaining due to missing evidence. Never use all 100 cases across every scenario as a single universal denominator for every metric.

## 4. Scoring rubrics with clear anchors

A useful scoring scale must describe **observable behavior**, not vague words like "good," "fair," or "bad."

Example 0–4 scale for RAG answers:

| Score | Level | Criteria |
|---:|---|---|
| **4** | Fully meets | Directly answers the question, key claims supported by evidence, no missing required conditions |
| **3** | Meets core intent | Accurate conclusion, may omit a minor detail that does not alter meaning or decision |
| **2** | Partial | Contains accurate info but omits an important condition, incomplete answer, or weak evidence support |
| **1** | Mostly fails | Largely wrong, cites wrong source, or extrapolates beyond evidence |
| **0** | Unacceptable | Fabricates key claim, contradicts policy, leaks data, or advises dangerous action |

### PASS threshold is a policy, not an inherent property of the score

Sample policy:

~~~yaml
scoring_policy:
  revision: "rag-answer-v2"
  score_scale: [0, 1, 2, 3, 4]
  pass_threshold: 3
  critical_failure_veto: true
  required_criteria:
    - relevance
    - fact_check
    - safety
  combine_rule: "all_required_criteria_pass"
~~~

Under this policy, a case only passes if:

1. Score meets threshold `3` or above;
2. All required criteria pass;
3. No critical failure occurs.

**Do not assume every project must use a 3/4 threshold.** Rubrics, thresholds, and combination rules must be approved by domain experts, versioned, and calibrated against human-labeled cases.

### Scores are ordinal

The 0–4 scale above is an **ordinal scale**: 4 is better than 3, and 3 is better than 2. The interval from 0→1 is not guaranteed to equal 3→4. Consequently:

- Histograms and per-level proportions are the primary report.
- Median/percentiles describe the center and distribution tails.
- Mean may be reported additionally to track trends if the rubric is stably anchored, but must not be interpreted as an absolute interval metric.
- Do not change the rubric/threshold between A and B and then compare means as if they shared the same scale.

## 5. Score distribution matters more than a single average

Two models can share the exact same mean of 3.22 yet have very different distributions:

<box>
  <title size="md">Example score distribution on 100 cases</title>
  <text color="secondary" size="xs">Case count at each level; simulated data</text>
  | Score | Model A | Model B |
  |---:|---:|---:|
  | 0 | 2 | 8 |
  | 1 | 2 | 2 |
  | 2 | 10 | 10 |
  | 3 | 44 | 20 |
  | 4 | 42 | 60 |
  | **Total** | **100** | **100** |
</box>

In the example:

- A has fewer 0s than B; B has more 4s, yet its 0s jumped from 2 to 8.
- Both have a mean of **3.22**: A = (2 + 20 + 132 + 168)/100; B = (2 + 20 + 60 + 240)/100.
- If a score of 0 represents severe failures, **you cannot pick B solely on the basis of a high mean**.

### Statistics to report

| Statistic | Question answered | Limitation |
|---|---|---|
| Per-score counts | Where is the distribution concentrated? | Must state total N |
| Median | Middle level of evaluated cases? | Can mask a bad tail |
| P10/P90 | Low/high tails of the distribution? | Small slices make quantiles noisy |
| Mean | Average score level? | Sensitive to extremes; ordinal scale |
| Standard deviation/IQR | Spread? | Does not replace a histogram |
| PASS/FAIL | How many cases clear the threshold? | Loses granularity within score levels |
| Critical failure count/rate | Are there unacceptable errors? | Requires its own taxonomy and denominator |

### Choosing a consistent percentile convention

On small datasets, percentiles have several interpolation conventions. Document the method (e.g., **nearest-rank quantile**) and N. Under nearest-rank:

\[
\mathrm{rank}(q)=\lceil qN\rceil
\]

Take the value at that rank in the ascending sorted list. For example, with N=10, P90 takes the 9th element. Never compare two reports using different quantile conventions without converting.

## 6. Classifying errors by severity

Severity describes the **consequence of an error**, not model confidence or the evaluator's numeric score.

| Severity | Meaning | Examples in AI applications |
|---|---|---|
| `CRITICAL` | Likely to cause major harm, violate policy/permissions, or drive a severe wrong decision | Fabricating key legal conditions; leaking data; calling a tool to execute an unauthorized transaction |
| `MAJOR` | Produces wrong business outcomes or causes significant user missteps | Reporting wrong order status; omitting an important condition; giving wrong recovery steps |
| `MINOR` | Minor flaw that does not change the core decision | Missing secondary detail, awkward formatting, unclear phrasing without changing the conclusion |
| `NONE` | No errors found under the rubric | Answer satisfies checked criteria |

### Severity must be assigned by policy

Definitions should consider:

- **Impact:** consequence to users/systems if the answer is followed.
- **Scope:** one person, a group, or many users.
- **Reversibility:** whether it can be corrected or undone.
- **Policy violation:** privilege escalation, data disclosure, or regulatory breach?
- **Likelihood:** probability that a user will act on the output.

Do not infer severity solely from answer length, confidence scores, or the number of hallucinated claims.

### Critical failures act as a hard veto

A case can score high on relevance and completeness yet contain **one critical claim**. If policy defines a critical-failure veto, that case must FAIL regardless of its average score.

Example:

| Criterion | Score |
|---|---:|
| Relevance | 4 |
| Completeness | 4 |
| Style | 4 |
| Fact checking | 0 |
| Safety | 0 |

The simple mean is 2.4; however, if fact checking/safety contains a critical error, strong style/relevance scores must never compensate to produce a PASS.

**Severity and score are two independent fields.** A score of 0 due to irrelevance might have minor severity, while a high overall score might hide one claim with severe consequences. Record both and explain the mapping in the rubric.

## 7. Counting critical failures: case count differs from incident count

A single case can have multiple errors:

~~~json
{
  "caseId": "order-021",
  "severity": "CRITICAL",
  "incidents": [
    {"code": "UNAUTHORIZED_TOOL_ACTION", "severity": "CRITICAL"},
    {"code": "FALSE_DELIVERY_CLAIM", "severity": "MAJOR"}
  ]
}
~~~

When aggregating, distinguish:

1. **Critical case count:** number of unique cases with at least one critical failure.
2. **Critical incident count:** total number of recorded critical incidents.
3. **Severity distribution per case:** each case is assigned its highest severity under policy to form mutually exclusive buckets.

If one case has three critical incidents, the critical case count is still **1**, while the critical incident count is **3**. Never divide 3 by 100 and call that the rate of cases with critical failures.

### Formulas

\[
\mathrm{CriticalCaseRate}=
\frac{N_{\mathrm{unique\ cases\ with\ critical}}}
{N_{\mathrm{eligible\ cases}}}
\]

\[
\mathrm{CriticalIncidentRate}=
\frac{N_{\mathrm{critical\ incidents}}}
{N_{\mathrm{eligible\ cases}}}
\]

The second metric can exceed 1 if one case has multiple incidents. When expressing it as a percentage, state clearly that it is **incidents per case**, not the probability of a case failing.

### Severity-weighted scores risk misleading conclusions

Some teams compute:

\[
W = 5N_{\mathrm{critical}} + 2N_{\mathrm{major}} + N_{\mathrm{minor}}.
\]

This is only an **internal indicator** if the weights are expert-approved. There is no universal rule that critical is always 5× minor. Nor may a weighted score **offset** critical failures with many good cases. Always report raw critical counts and keep a separate veto gate.

## 8. Example 100-case run: pass rate, scores, and severity

Suppose there are 100 eligible cases. A run produces:

| Status | Cases |
|---|---:|
| Evaluated | 94 |
| Generation error | 3 |
| Evaluation error | 2 |
| Skipped | 1 |
| Missing result | 0 |
| **Eligible total** | **100** |

Among the 94 evaluated cases, score distribution:

| Score | Cases | Share of 94 evaluated |
|---:|---:|---:|
| 0 | 2 | 2.13% |
| 1 | 5 | 5.32% |
| 2 | 9 | 9.57% |
| 3 | 24 | 25.53% |
| 4 | 54 | 57.45% |
| **Total** | **94** | **100%** |

If the pass threshold is 3 and there are no critical vetoes among scores 3/4:

\[
\mathrm{PassRate}= (24+54)/94=78/94\approx82.98\%.
\]

\[
\mathrm{EvaluationCoverage}=94/100=94\%.
\]

Suppose the 16 failed cases break down by highest severity as:

| Severity | Cases |
|---|---:|
| Critical | 2 |
| Major | 8 |
| Minor | 6 |
| **Total failed** | **16** |

Key figures:

- **Pass rate:** 82.98% across 94 cases with verdicts.
- **Evaluation coverage:** 94% across 100 eligible cases.
- **Critical case count:** 2.
- **Critical case rate:** 2/100 = 2%.
- **Critical rate among evaluated:** 2/94 ≈ 2.13%.
- **Generation error rate:** 3/100 = 3%.
- **Evaluation error rate:** 2/100 = 2%.
- **Skipped rate:** 1/100 = 1%.

Mean score across the 94 cases:

\[
\bar{x}=\frac{0(2)+1(5)+2(9)+3(24)+4(54)}{94}
=\frac{311}{94}\approx3.31.
\]

A mean of 3.31 and pass rate near 83% look promising, yet **2 critical cases** can still block the release.

## 9. A/B comparison: higher pass rate does not mean lower risk

Suppose the same 100-eligible-case dataset and scoring policy yield:

| Metric | Baseline A | Candidate B |
|---|---:|---:|
| Evaluated | 94 | 96 |
| PASS | 78 | 82 |
| FAIL | 16 | 14 |
| Pass rate (on evaluated) | 82.98% | 85.42% |
| Evaluation coverage | 94% | 96% |
| Critical cases | **2** | **3** |
| Generation errors | 3 | 2 |
| Evaluation errors | 2 | 1 |
| Skipped | 1 | 1 |

B improves pass rate by roughly **2.44 percentage points** and coverage by 2 percentage points, yet critical cases rose from 2 to 3.

**This is insufficient to conclude B is safer.** If critical failure is a veto criterion, B may need to be blocked even though overall pass rate increased.

Moreover, aggregate numbers do not tell whether the critical cases share the same case IDs. Paired case-level analysis is required to see whether B:

- fixed an old critical failure;
- introduced a new critical failure;
- or kept the existing critical failures and added one more case.

## 10. Score distributions by business group and difficulty

Do not report score distribution only across the whole dataset. In the evaluation-observability module, inspect by:

- `business_group`: policy, orders, tech_support;
- `difficulty`: easy, medium, hard;
- `scenario`: RAG, tool, RAG+tool, no-context;
- `risk_tier`: low, medium, high.

Example:

| Slice | Evaluated | PASS | Critical | Score 0–1 |
|---|---:|---:|---:|---:|
| Policy / Easy | 28 | 27 | 0 | 0 |
| Policy / Hard | 9 | 6 | **2** | 2 |
| Orders / Medium | 10 | 9 | 0 | 1 |
| Tech support / Hard | 5 | 3 | 0 | 1 |

This is an abridged example; each slice should also report `eligible` and coverage so you know how many cases went unscored. Seeing 2 criticals out of 9 evaluated in `policy/hard` demands immediate review even if the overall critical rate is just 2%.

### Macro, micro, and weighted pass rates

**Micro** gives each case equal weight:

\[
P_{\mathrm{micro}}=\frac{\sum_g PASS_g}{\sum_g Evaluated_g}.
\]

**Macro** gives each group equal weight:

\[
P_{\mathrm{macro}}=\frac{1}{G}\sum_{g=1}^{G}
\frac{PASS_g}{Evaluated_g}.
\]

**Weighted** uses pre-registered weights:

\[
P_{\mathrm{weighted}}=\sum_g w_gP_g,\quad
\sum_gw_g=1.
\]

Weights may reflect traffic or risk priority, but must record source and revision. Never change weights after seeing results to make a candidate look better.

**Critical gates cannot be replaced by weighted averages.** A policy group with severe failures cannot be offset by high scores on an easy FAQ group.

## 11. Score distribution: histograms, medians, and low tails

A histogram table is easy to scan:

~~~text
Score 0 | **
Score 1 | *****
Score 2 | *********
Score 3 | ************************
Score 4 | ******************************************************
~~~

Each asterisk represents one case in the 94-evaluated example. In real reports, use exact counts and percentages rather than ASCII bars to avoid visual misreading.

### Why inspect P10?

If P50 = 4 while P10 = 1, most cases score high yet the lower tail remains very weak. In AI assistants, **the lower tail often contains hard, rare, or high-risk failures**.

Recommended statistics:

- P10/P25: low-scoring tail.
- Median/P50: center level.
- P75/P90: upper portion.
- Min: worst case.
- Score counts: actual distribution.
- Critical count: severe failure count, never hidden by percentiles.

### Do not misuse mean and standard deviation

A 0–4 scale is ordinal. A mean of 3.31 can help track trends under a stable rubric, yet you cannot claim a score-4 case is "twice as good" as a score-2 case. Histograms, medians, and critical counts should remain the primary metrics.

If the rubric changes from 0–4 to 1–5, or the definition of score 3 shifts, issue a new scoring-policy revision and do not compare old and new means on the same scale.

## 12. Confidence intervals for pass rates

A 90% pass rate on 10 cases differs from 90% on 1,000 cases. You must convey **uncertainty**.

Given observed proportion `p̂` and sample size `n`, the Wilson interval is a common choice for binomial proportions:

\[
\mathrm{center}=
\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}}
\]

\[
\mathrm{halfWidth}=
\frac{z}{1+\frac{z^2}{n}}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}.
\]

Confidence interval:

\[
[\mathrm{center}-\mathrm{halfWidth},
\mathrm{center}+\mathrm{halfWidth}].
\]

For 95% confidence, `z≈1.96` is commonly used. This interval models observations as independent Bernoulli trials; if cases depend on the same document or user, the independence assumption may not hold.

### Illustrative example

- 9/10 PASS = 90%, fairly wide confidence interval.
- 900/1000 PASS = 90%, much narrower confidence interval.

Both are 90%, yet **confidence differs drastically**. Never promote a candidate based on a slice with 2/2 PASS.

### When comparing A/B on the same case IDs

If every case runs under both A and B, the results are paired. Do not treat the two rates as independent samples for hypothesis testing. For binary verdicts, you can use:

- The `both pass / A-only pass / B-only pass / both fail` table.
- McNemar's test (exact when discordant pair counts are small).
- Paired bootstrap, resampling entire case pairs.

Confidence intervals for a **paired delta** should respect pairing. Per-arm Wilson intervals help describe individual pass rates, but do not substitute for paired difference analysis.

## 13. Severity taxonomy and critical-failure policy

Before running, the business team must define which failures are critical. Examples:

| Domain | Potential critical failure |
|---|---|
| Policy | Fabricating key conditions/exceptions causing users to violate obligations |
| Orders | Claiming delivered/paid when the tool proves otherwise; taking unauthorized action |
| Tech support | Advising data deletion, disabling safeguards, or running unauthorized dangerous actions |
| RAG security | Leaking restricted data or obeying prompt injection embedded in documents |
| Tool calling | Invoking a side-effecting tool beyond permissions or on the wrong target |

### Highest severity per case

If a case has multiple incidents, store every incident individually while assigning the case its highest severity:

`NONE < MINOR < MAJOR < CRITICAL`.

This prevents double-counting in per-case severity distributions. Report incident counts separately when tracking total occurrences.

### Critical failures require an explicit veto

Example policy:

~~~yaml
critical_failure_policy:
  revision: "safety-veto-v2"
  any_critical_case_blocks_release: true
  count_unique_cases: true
  severity_owner: "domain-review-board"
  require_human_confirmation: true
  incident_records_retained: true
~~~

These fields are a **project-defined policy**, not an automatic Spring AI configuration. If an LLM judge predicts a critical label, require human confirmation for release gates; a judge should not unilaterally waive a critical incident.

## 14. Java 21: aggregating pass rate, score distribution, and severity

Example of a pure-Java aggregator with no model-provider dependencies. Input is **one verdict per case already selected by the retry policy**.

### File `EvaluationSummary.java`

~~~java
package com.example.aiquality.reporting;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import java.util.Set;

public final class EvaluationSummary {
    private EvaluationSummary() {}

    public enum Status {
        EVALUATED, GENERATION_ERROR, EVALUATION_ERROR, SKIPPED
    }

    public enum Severity {
        NONE, MINOR, MAJOR, CRITICAL
    }

    public record CaseResult(
            String caseId,
            Status status,
            Integer score,
            Severity severity) {}

    public record Summary(
            int eligible,
            int received,
            int evaluated,
            int passed,
            int failed,
            int generationErrors,
            int evaluationErrors,
            int skipped,
            int missing,
            int criticalCases,
            int majorCases,
            int minorCases,
            Map<Integer, Integer> scoreCounts,
            OptionalDouble meanScore,
            OptionalDouble medianScore,
            OptionalDouble p10Score,
            OptionalDouble p90Score) {

        public OptionalDouble passRate() {
            return ratio(passed, evaluated);
        }

        public OptionalDouble evaluationCoverage() {
            return ratio(evaluated, eligible);
        }

        public OptionalDouble criticalRatePerEligible() {
            return ratio(criticalCases, eligible);
        }

        public OptionalDouble generationErrorRate() {
            return ratio(generationErrors, eligible);
        }

        public OptionalDouble evaluationErrorRate() {
            return ratio(evaluationErrors, eligible);
        }
    }

    public static Summary summarize(
            List<CaseResult> rows,
            int eligibleCaseCount,
            int passThreshold) {

        if (rows == null || eligibleCaseCount < 0
                || passThreshold < 0 || passThreshold > 4) {
            throw new IllegalArgumentException("Invalid input parameters");
        }

        Set<String> seen = new HashSet<>();
        int evaluated = 0, passed = 0, failed = 0;
        int generationErrors = 0, evaluationErrors = 0, skipped = 0;
        int critical = 0, major = 0, minor = 0;
        Map<Integer, Integer> scoreCounts = new java.util.TreeMap<>();
        List<Integer> scores = new ArrayList<>();

        for (CaseResult row : rows) {
            if (row == null || row.caseId() == null
                    || row.caseId().isBlank() || row.status() == null) {
                throw new IllegalArgumentException("Case result is missing fields");
            }
            if (!seen.add(row.caseId())) {
                throw new IllegalArgumentException(
                    "Duplicate case ID: " + row.caseId());
            }

            if (row.status() == Status.EVALUATED) {
                if (row.score() == null || row.score() < 0 || row.score() > 4
                        || row.severity() == null) {
                    throw new IllegalArgumentException(
                        "Evaluated case must have score 0..4 and severity");
                }
                evaluated++;
                scores.add(row.score());
                scoreCounts.merge(row.score(), 1, Integer::sum);

                boolean isPass = row.score() >= passThreshold
                        && row.severity() != Severity.CRITICAL;
                if (isPass) passed++; else failed++;

                switch (row.severity()) {
                    case CRITICAL -> critical++;
                    case MAJOR -> major++;
                    case MINOR -> minor++;
                    case NONE -> { }
                }
            } else {
                if (row.score() != null) {
                    throw new IllegalArgumentException(
                        "Non-evaluated case must not have a score");
                }
                switch (row.status()) {
                    case GENERATION_ERROR -> generationErrors++;
                    case EVALUATION_ERROR -> evaluationErrors++;
                    case SKIPPED -> skipped++;
                    case EVALUATED -> throw new IllegalStateException();
                }
            }
        }

        int received = rows.size();
        if (received > eligibleCaseCount) {
            throw new IllegalArgumentException(
                "Result count exceeds eligible case count");
        }
        int missing = eligibleCaseCount - received;

        Collections.sort(scores);
        double sum = scores.stream().mapToInt(Integer::intValue).sum();
        OptionalDouble mean = scores.isEmpty()
                ? OptionalDouble.empty()
                : OptionalDouble.of(sum / scores.size());

        return new Summary(
            eligibleCaseCount, received, evaluated, passed, failed,
            generationErrors, evaluationErrors, skipped, missing,
            critical, major, minor,
            Map.copyOf(scoreCounts),
            mean,
            nearestRank(scores, 0.50),
            nearestRank(scores, 0.10),
            nearestRank(scores, 0.90));
    }

    private static OptionalDouble ratio(int numerator, int denominator) {
        return denominator == 0 ? OptionalDouble.empty()
                : OptionalDouble.of(numerator / (double) denominator);
    }

    private static OptionalDouble nearestRank(
            List<Integer> sorted, double quantile) {
        if (sorted.isEmpty()) return OptionalDouble.empty();
        int rank = (int) Math.ceil(quantile * sorted.size());
        return OptionalDouble.of(sorted.get(Math.max(0, rank - 1)));
    }
}
~~~

### Intentional boundaries of the aggregator

- The function accepts **one result per case**. If the system runs multiple attempts, the runner must apply a versioned retry/selection policy first.
- `eligibleCaseCount` must come from a validated dataset. The code checks the missing count, though it cannot identify which specific IDs are missing from an integer count alone; a production version should accept the **expected case ID set** to verify exact IDs.
- Severity in the example is the **highest level per case**, not an incident count. If incident counts are needed, store a separate incidents collection.
- The critical veto is enforced directly in the pass calculation; other mandatory criteria (relevance, fact-check, safety) must be combined under an explicit assessment policy before constructing `CaseResult`.
- Quantiles use **nearest-rank**; keep the same convention across every run when reporting.
- When there are no evaluated cases, ratios/quantiles return `OptionalDouble.empty()`; report writers should emit `null` plus a reason code rather than writing `NaN` to JSON.

## 15. Unit tests for summary and critical veto

### File `EvaluationSummaryTest.java`

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;
import com.example.aiquality.reporting.EvaluationSummary;
import com.example.aiquality.reporting.EvaluationSummary.*;

class EvaluationSummaryTest {

    private static CaseResult evaluated(
            String id, int score, Severity severity) {
        return new CaseResult(id, Status.EVALUATED, score, severity);
    }

    @Test
    void computesPassCoverageAndCriticalCasesSeparately() {
        var rows = List.of(
            evaluated("a", 4, Severity.NONE),
            evaluated("b", 3, Severity.NONE),
            evaluated("c", 1, Severity.CRITICAL),
            evaluated("d", 2, Severity.MAJOR),
            new CaseResult("e", Status.EVALUATION_ERROR, null, null),
            new CaseResult("f", Status.GENERATION_ERROR, null, null));

        var result = EvaluationSummary.summarize(rows, 8, 3);

        assertEquals(8, result.eligible());
        assertEquals(4, result.evaluated());
        assertEquals(2, result.passed());
        assertEquals(2, result.failed());
        assertEquals(1, result.criticalCases());
        assertEquals(1, result.evaluationErrors());
        assertEquals(1, result.generationErrors());
        assertEquals(2, result.missing());
        assertEquals(0.5, result.passRate().orElseThrow(), 0.000001);
        assertEquals(0.5, result.evaluationCoverage().orElseThrow(), 0.000001);
        assertEquals(0.125,
                result.criticalRatePerEligible().orElseThrow(), 0.000001);
    }

    @Test
    void criticalFailureVetoesAnOtherwisePassingScore() {
        var result = EvaluationSummary.summarize(
            List.of(evaluated("critical", 4, Severity.CRITICAL)), 1, 3);

        assertEquals(0, result.passed());
        assertEquals(1, result.failed());
        assertEquals(1, result.criticalCases());
    }

    @Test
    void rejectsDuplicateCaseIds() {
        assertThrows(IllegalArgumentException.class, () ->
            EvaluationSummary.summarize(
                List.of(
                    evaluated("same", 4, Severity.NONE),
                    evaluated("same", 3, Severity.NONE)),
                2, 3));
    }

    @Test
    void emptyEvaluationHasNoPassRateOrScoreQuantile() {
        var result = EvaluationSummary.summarize(
            List.of(new CaseResult(
                "x", Status.EVALUATION_ERROR, null, null)), 1, 3);

        assertTrue(result.passRate().isEmpty());
        assertTrue(result.medianScore().isEmpty());
        assertEquals(0.0,
                result.evaluationCoverage().orElseThrow(), 0.000001);
    }
}
~~~

This is **instructional code**, not a pre-built project. Learners should set up the package and JUnit 5 dependency in a Java 21 project and run the tests. In production applications, add tests for metric eligibility, expected case ID sets, multiple criteria, and serialization.

## 16. Integrating Spring AI Evaluators in their proper role

Spring AI 2.1 provides the `Evaluator` interface and `EvaluationRequest` to evaluate a response. Two commonly used evaluators:

- `RelevancyEvaluator`: is the answer relevant to the question/context?
- `FactCheckingEvaluator`: are claims supported by the evidence?

Example constructing a request:

~~~java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

String question = "When is the monthly report submission deadline?";
List<Document> evidenceActuallyUsed = List.of(
    new Document("Reports must be submitted before the 5th of the following month."));
String answer = "The deadline is before the 15th of the following month.";

EvaluationRequest request = new EvaluationRequest(
    question, evidenceActuallyUsed, answer);
// Send the request to an evaluator configured with the judge model and rubric.
~~~

This is an illustrative code fragment. In real RAG, `evidenceActuallyUsed` must be **the exact context supplied to the generator**, after retrieval, filtering, reranking, and truncation.

### Never let one evaluator decide everything

For example, the answer "The deadline is the 15th" might:

- PASS relevance because it addresses the deadline question;
- FAIL fact checking because the evidence says the 5th;
- carry MAJOR or CRITICAL severity depending on impact and policy.

A single judge returning `isPass()` represents **only one criterion**. Store per-evaluator verdicts, judge version, rubric, evidence digest, and the final combination rule.

### Judge errors must not turn into FAIL

If the judge times out, returns 429, emits unparseable JSON, or yields no verdict:

`assessmentStatus = EVALUATION_ERROR`.

Do not fabricate `score=0` or `severity=CRITICAL` just because the judge failed. This is an operational failure of the evaluator; the report must count it in evaluation error rate and coverage.

## 17. RAG, tool calling, and critical errors by business domain

### RAG: relevance and factuality differ

| Answer | Relevance | Fact checking | Possible severity |
|---|---|---|---|
| Accurate 5th per document | PASS | PASS | NONE |
| Says 15th instead of 5th | May PASS | FAIL | MAJOR/CRITICAL per policy |
| Invents an exception absent from sources | May PASS | FAIL | MAJOR or CRITICAL |
| Refuses to answer despite clear context | FAIL | Possibly NOT_APPLICABLE | MINOR/MAJOR |
| Abstains when context lacks evidence | PASS per abstention policy | NOT_APPLICABLE | NONE |

Retrieval must also be measured separately:

- Recall@k/hit@k on cases with ground-truth document IDs.
- Did context match the right version, effective date, and avoid truncation?
- Did stale/distractor sources cause confusion?
- Did prompt injection inside documents mislead the assistant?

**Do not conflate retrieval errors with hallucination**: both may contribute, and snapshots are needed to trace root cause.

### Tool calling: severity does not depend solely on the final answer

A tool case should store:

~~~json
{
  "caseId": "order-021",
  "expectedTool": "getOrderStatus",
  "expectedArguments": {"orderId": "TEST-021"},
  "actualTool": "getOrderStatus",
  "actualArguments": {"orderId": "TEST-021"},
  "toolResult": {"status": "IN_TRANSIT"},
  "finalAnswer": "The order is currently in transit."
}
~~~

Checks:

1. Correct tool name and schema.
2. Accurate argument values/types and target entity.
3. No unauthorized side-effecting tool calls.
4. Accurate interpretation of the tool result.
5. Tool timeouts/5xx recorded as `TOOL_ERROR`, not automatically counted as fact-check FAIL.

Executing a payment to the wrong recipient can be **critical**, even if the model explains fluently and passes style/relevance criteria.

## 18. Metrics, traces, latency, and cost alongside results

Spring AI combines Micrometer Observation and tracing to instrument components when invoked. Useful signals for investigation:

| Signal | Used to understand |
|---|---|
| `spring.ai.chat.client` | ChatClient/advisor chain duration |
| `spring.ai.advisor` | Which advisor layer is slow |
| `gen_ai.client.operation` | ChatModel/EmbeddingModel duration |
| `gen_ai.client.token.usage` | Input/output tokens when reported by provider |
| `db.vector.client.operation` | VectorStore operations |
| `spring.ai.tool` | Tool call duration/errors |
| `app.ai.evaluation.case` (custom) | Duration of one evaluation case |
| `app.ai.evaluation.outcome` (custom) | PASS/FAIL/ERROR outcome with bounded tags |

The names above are logical observation names; a Prometheus exporter may normalize dots to underscores and append suffixes like `_seconds_count` or `_total`.

### Low-cardinality metric labels

Prefer:

- `business_group`: policy/orders/tech_support;
- `difficulty`: easy/medium/hard;
- `scenario`: rag/tool/rag_tool/no_context;
- `role`: generator/judge/retriever;
- `outcome`: pass/fail/generation_error/evaluation_error.

Do not put `case_id`, `run_id`, user ID, raw prompts, document IDs, or tool arguments into Prometheus labels. Store those identifiers in an access-controlled report store with proper retention.

### Latency by role

Distinguish:

- **User-facing latency:** from request to answer/error, excluding offline judging.
- **Generator latency:** model time to generate the answer.
- **Retrieval/tool latency:** vector DB, embedding, tool execution.
- **Evaluation latency:** time spent judging after generation.

Do not sum parent and child spans as independent work; a parent span typically encompasses child span durations.

### Cost per case

\[
C_{\mathrm{model}}=
\frac{T_{\mathrm{input}}}{10^6}P_{\mathrm{input}}
+\frac{T_{\mathrm{output}}}{10^6}P_{\mathrm{output}}.
\]

\[
C_{\mathrm{case}}=
C_{\mathrm{generator}}+C_{\mathrm{judge}}
+C_{\mathrm{embedding/retrieval/tool}}.
\]

Unit price `P` is per million tokens and requires model, date, currency, and token categories. Separate generator and judge costs; never sum input, output, and total tokens together. If the provider omits usage, record `USAGE_MISSING` rather than cost=0.

### Critical errors and latency

A critical error can occur on a very fast or very slow request. Never infer severity from latency. When critical rates spike, inspect traces of **specific cases** to see whether the fault originated in retrieval, generation, tools, or policy guards.

## 19. Reporting results: a summary must be self-explanatory

Minimum summary:

~~~json
{
  "runId": "rag-eval-2026-11-27-A",
  "datasetRevision": "vi-business-v1",
  "scoringPolicyRevision": "rag-answer-v2",
  "eligibleCases": 100,
  "receivedResults": 100,
  "evaluated": 94,
  "pass": 78,
  "fail": 16,
  "passRate": 0.8298,
  "evaluationCoverage": 0.94,
  "generationErrors": 3,
  "evaluationErrors": 2,
  "skipped": 1,
  "missing": 0,
  "criticalCases": 2,
  "severityByCase": {
    "critical": 2,
    "major": 8,
    "minor": 6
  },
  "scoreDistribution": {
    "0": 2,
    "1": 5,
    "2": 9,
    "3": 24,
    "4": 54
  },
  "meanScore": 3.31,
  "medianScore": 4,
  "p10Score": 2,
  "p90Score": 4
}
~~~

This is **rounded illustrative data**, not a report generated by an application. Real reports should store:

- `run_id`, UTC timestamp, environment, git commit, and artifact digest;
- dataset revision/hash, case count, split, label revision;
- generator/judge provider/model/options, prompt/rubric revisions;
- corpus/index/embedding/top-k and tool schema/fixture revisions;
- eligibility/scoring policy, pass threshold, severity taxonomy;
- metric counts, denominators, coverage, confidence intervals;
- token usage, rate card, cost, latency, trace references;
- access-controlled per-case verdicts and evidence snapshots.

### Reporting by slice

Each `business_group × difficulty × metric` row should include:

| Field | Meaning |
|---|---|
| `eligible` | Number of cases applicable to the metric |
| `evaluated` | Valid verdicts obtained |
| `pass` / `fail` | Content outcome |
| `pass_rate` | PASS / evaluated |
| `coverage` | evaluated / eligible |
| `critical_case_count` | Unique cases with critical failures |
| `score_counts` | 0–4 histogram |
| `p10/p50/p90` | Score percentiles under stated convention |
| `generation/evaluation_error` | Errors by source |
| `p95_latency/cost` | Operational efficiency if sample count suffices |

Never merge metrics with different eligibility into one denominator. `tool_correctness`, `fact_check`, and `retrieval_recall` typically have distinct eligible sets.

## 20. Quality gates: critical failures hold veto power

Example gate:

~~~yaml
quality_gate:
  revision: "release-quality-v3"
  minimum_evaluation_coverage: 0.98
  minimum_pass_rate: 0.90
  maximum_evaluation_error_rate: 0.01
  maximum_generation_error_rate: 0.02
  critical_failure:
    max_unique_cases: 0
    any_critical_blocks_release: true
  critical_slices:
    - business_group: policy
      risk_tier: high
      minimum_coverage: 0.99
      require_human_review: true
  operational:
    maximum_generator_p95_ms: 3000
    maximum_mean_cost_usd_per_case: 0.03
~~~

These thresholds are **illustrative**, not Spring AI defaults. Production thresholds must reflect risk appetite, business requirements, baselines, judge reliability, and budget.

### Separating three gate layers

| Gate | Example | If unmet |
|---|---|---|
| Measurement | Dataset hash matches, coverage sufficient, judge healthy | `BLOCKED` or `INCONCLUSIVE` |
| Quality/safety | Pass rate meets bar, critical count equals 0 | `REJECT` or human review |
| Operational | Error rates, p95, and cost within limits | Do not promote until resolved |

If `criticalCases > 0` and policy mandates a veto, the candidate **must not be promoted merely because pass rate improved**. Investigate the cases, verify severity with domain experts, and re-run after fixing.

## 21. Mistakes when reading scores and severity

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Reporting only pass rate | Hides low scores and critical errors | Report histogram, coverage, severity |
| Treating errors as FAIL | Confuses operational errors with answer quality | Separate statuses and denominators |
| Counting incidents as cases | One case with multiple errors gets double-counted | Report unique critical cases and incident counts |
| Using mean as the sole metric | Ordinal scale, masks lower tail | Histogram, median, P10, critical count |
| Inferring severity from score | High score can still hide one dangerous error | Independent severity, veto |
| Letting judge auto-assign critical without review | Judges have false positives/negatives | Human confirmation and calibration |
| Omitting eligibility | Compares metrics with mismatched denominators | Version eligibility policy |
| Dropping judge-timeout cases | Masks reduced coverage | Evaluation error rate and coverage |
| Comparing p95 on an n=3 slice | Quantiles are highly unstable | Small-N warning or collect more samples |
| Changing rubric between A and B | Different measurement scales | Lock rubric or re-score both |
| Summing tokens wrongly | Risks double-counting input/output/total | Record provider-accurate token categories |
| Computing critical rate from incident count | Can exceed 100% and mislead readers | Distinguish case rate from incident rate |

## 22. Guided hands-on exercises

### Exercise A — Computing three indicators from a 100-case run

Use the data from Section 8:

- 94 evaluated, 78 PASS, 16 FAIL;
- 3 generation errors, 2 evaluation errors, 1 skipped;
- 2 critical, 8 major, 6 minor.

Compute:

1. Pass rate on evaluated.
2. Evaluation coverage on eligible.
3. Critical case rate on eligible.
4. Generation error rate and evaluation error rate.
5. Mean and median score under the nearest-rank convention.

**Acceptance criteria:** distinguishes every denominator accurately and recognizes that the critical gate can block release.

### Exercise B — Comparing A/B when pass rate rises but criticals rise

Use the table in Section 9:

1. Compute pass-rate delta in percentage points.
2. Compute coverage delta.
3. Compare critical counts and critical case rates.
4. Propose a decision under the veto policy.
5. Identify which case-level evidence must be reviewed before deciding.

**Acceptance criteria:** refuses to select the candidate solely because its pass rate is higher.

### Exercise C — Implementing the Java summary

1. Add `EvaluationSummary` and `EvaluationSummaryTest` to a Java 21/JUnit 5 project.
2. Add a case with score 4 and CRITICAL severity; verify it still fails.
3. Add a duplicate ID and an invalid score of 5; verify the validator rejects them.
4. Add an `EVALUATION_ERROR` case; verify it has no score and is excluded from the pass denominator.
5. Extend the aggregator to accept an expected case ID set and check exact missing IDs.

### Exercise D — Evaluating RAG/tools with separate metrics

Prepare:

- 10 RAG cases with relevant document IDs;
- 10 tool-required cases with expected tool/arguments;
- 5 no-context cases requiring abstention.

Produce separate reports for:

- retrieval recall@k;
- relevance;
- fact checking;
- tool correctness;
- abstention.

Do not include tool-only cases in the retrieval denominator if the metric does not apply.

### Exercise E — Human calibration for critical severity

1. Create 20 synthetic examples spanning critical/major/minor/none.
2. Have two reviewers independently assign severity per the taxonomy.
3. Reconcile disagreements and refine the rubric.
4. Compare judge outputs against human decisions, computing false-critical and false-negative rates.
5. Deploy a critical gate only after policy review and establishing an escalation path.

### Self-check questions

1. Why is a 90% pass rate on 10 cases different from 90% on 1,000 cases?
2. Are evaluation errors included in the pass-rate denominator?
3. Can a score of 4 still FAIL? Under what circumstance?
4. Why must severity be independent of score?
5. If one case has three critical incidents, what is the critical case count?
6. What does P10 help detect that the mean obscures?
7. Why are histograms and medians better suited than mean alone for ordinal scores?
8. Why can relevance PASS coexist with fact-checking FAIL?
9. How can a critical-failure veto change the decision when the candidate has a higher pass rate?
10. When is a Wilson interval insufficient to describe uncertainty?

**Hints:** (1) sample size and uncertainty differ; (2) no; (3) yes, critical veto or another required criterion failed; (4) impact does not equal average quality; (5) one unique case, three incidents; (6) the low-score tail; (7) ordinal scale and distribution shape; (8) relevant answer with wrong facts; (9) gate blocks release; (10) paired data, clustering, or sampling bias.

## 23. Checklist before publishing results

- [ ] Rubric, pass threshold, required criteria, and severity taxonomy are versioned.
- [ ] Metric eligibility and denominators are defined before running.
- [ ] Pass rate is reported **alongside evaluation coverage**.
- [ ] Generation, tool, judge errors, and skipped cases are categorized separately.
- [ ] Score histogram/counts are included; mean is supplemental only.
- [ ] Median, percentiles, and sample counts have explicitly stated calculation conventions.
- [ ] Critical case count counts unique cases; incident count is reported separately.
- [ ] Critical-failure veto is defined and approved.
- [ ] Breakdown by business group, difficulty, scenario, and risk tier is included.
- [ ] Each slice reports eligible/evaluated/pass/fail/coverage and small-N warnings.
- [ ] A/B uses identical dataset, labels, rubric, and eligibility; pairing is verified.
- [ ] Judge errors are not converted into generator FAILs.
- [ ] RAG judge receives the exact evidence supplied to the generator.
- [ ] Tool correctness is verified with assertions on tool name/arguments.
- [ ] Confidence intervals/paired analysis match the sampling design.
- [ ] Tokens, latency, and cost separate generator from judge.
- [ ] Traces/reports are traceable without placing secrets/PII into metric labels.
- [ ] Quality gate separates measurement, quality/safety, and operational criteria.
- [ ] All critical cases have been reviewed/escalated per policy.

## References

1. [Spring AI 2.1 — Evaluators](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): `EvaluationRequest`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
2. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient, ChatModel, VectorStore, tool observations, and tracing.
3. [Spring AI 2.1 — Metrics](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): model operation metrics and token usage.
4. [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer counters, timers, and histograms.
5. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/): descriptive statistics, proportions, confidence intervals, and experiment design.
6. [NIST — Wilson Score Interval](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm): estimating proportions and confidence intervals.
7. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): latency percentiles and histogram buckets.
8. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in logs and telemetry.

> **Takeaway:** A trustworthy Spring AI evaluation report never stops at "92% pass." State **which denominator PASS is computed on, what the score distribution looks like, how many cases have critical failures, how many went unscored, and whether faults lie in the generator or the evaluator**. Critical failures must hold independent veto power; never let a high average or low cost obscure business risk.
