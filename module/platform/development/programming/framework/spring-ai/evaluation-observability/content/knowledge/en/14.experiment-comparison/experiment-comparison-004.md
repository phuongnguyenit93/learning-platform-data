# Evaluating Variance Across Multiple Runs

> **Chapter:** Experiment Comparison
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool calling tests; combine metrics, traces, cost, and latency to pinpoint regressions across prompt, model, and pipeline versions.
>
> **Technology context:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Numbers in this lesson are synthetic examples for learning measurement design, not benchmark results for a specific model.

## 1. Why is a single run not enough?

A regression suite has 100 scenarios. Today the application scores 91 PASS; re-run tomorrow it scores only 87 PASS, even though the team changed neither prompts nor code. Storing only a single number per version makes it hard to tell:

- Is the gap **random fluctuation** of the model or a real regression?
- Did the generator produce different answers for the same question?
- Did the judge LLM flip its verdict even though the answer/evidence did not change?
- Did the provider route the model alias to a different backend revision?
- Did the vector index, corpus, or tool outputs change between the two runs?
- Did quotas, retries, concurrency, or latency drop verdicts on hard cases?

In Spring AI applications, **one run is a single observation sample**, not an absolute truth about model quality. You must repeat runs under controlled conditions, retain per-case results, and analyze variance.

The goal is not merely finding the highest average score. You need to know **how stable the system is, which scenarios flip verdicts, whether variance comes from the generator or evaluator, and whether quality is drifting downward over time**.

### Learning outcomes

After this lesson, you can:

1. Distinguish **repeatability**, **reproducibility**, stochastic variation, and drift.
2. Design multiple runs on the same dataset using run manifests and run blocks.
3. Separate generator, retriever, tool, and judge variance.
4. Measure per-run pass rate, mean across runs, standard deviation, confidence intervals, and coverage.
5. Compute **pass probability**, verdict flip rate, and per-case stability.
6. Identify flaky cases, technical errors, and provider/time-window variations.
7. Write a Java 21 aggregator and JUnit tests for repeated runs.
8. Compare A/B across paired run blocks without treating repeated requests as independent observations.
9. Combine score distributions, critical failures, metrics, traces, latency, tokens, and cost in release decisions.

## 2. Concepts to distinguish

| Concept | Meaning in evaluation |
|---|---|
| **Repeatability** | For the same team, environment, and nearly identical conditions, how consistent are repeated runs? |
| **Reproducibility** | Can another team use the described manifest, artifacts, and environment to re-run the experiment and verify the conclusion? |
| **Stochastic variation** | Outputs vary despite fixed configuration and inputs, e.g., due to sampling or serving behavior |
| **Drift** | Quality or output distribution shifts systematically over time due to model, data, traffic, provider, or environment changes |
| **Flaky case** | A scenario that sometimes PASSes, sometimes FAILs, or lacks a verdict across repeated runs |

A pipeline can be **repeatable yet not reproducible** if only one person's machine holds an undocumented configuration. Conversely, a manifest can be complete yet a hosted LLM still fails to emit token-identical outputs because the provider updates its backend or sampling.

### Do not equate temperature=0 with strict determinism

`temperature=0` generally reduces sampling randomness, but does not guarantee token-identical outputs across API calls. A provider may:

- swap the model revision behind an alias;
- change hardware, batching, or inference backends;
- update safety policies, tokenizers, or serving logic;
- route requests across multiple deployments;
- lack seed support or support seeds only conditionally.

Therefore, record the **requested model ID**, resolved revision when published by the provider, actual request options, and response metadata. If the resolved revision is unknown, record `null` or `unknown`; never guess it.

## 3. Sources of variance in Spring AI applications

A run can vary across multiple layers:

| Layer | Source of variance | Symptom |
|---|---|---|
| Generator | Sampling, model alias, provider backend, safety behavior | Different answer despite identical question/context |
| Prompt | Template revision, rendered variables, history, truncation | Different rendered prompt digest |
| Retrieval | Corpus updates, index rebuilds, embeddings, filters, reranker | Different retrieved document IDs |
| Context assembly | Chunk ordering, deduplication, token budget | Different context hash/length |
| Tool | External state, timeouts, retries, API contract, fixtures | Different tool output/arguments/status |
| Judge | Model/prompt/rubric, sampling, parsing | Same answer yet different verdict |
| Runtime | JDK/dependencies, concurrency, queues, memory | Changed latency/errors |
| Provider/network | Rate limits, overload, routing, region | 429/5xx/timeouts, rising tail latency |
| Dataset | Labels, source documents, case selection | Changed denominator/ground truth |
| Telemetry | Sampling, exporter, retention, schema | Missing traces or renamed metrics |

**Do not lump all variance into "the model is unstable."** A random FAIL caused by a judge timeout is an evaluator/availability issue; a wrong answer after clean execution is a quality issue; changed context is a retrieval/evidence issue.

## 4. Units of measurement and data structure for repeated runs

A repeated-run experiment has these levels:

~~~text
Experiment
  ├── Arm A (baseline)
  │     ├── Run block 01
  │     │     ├── Case 001 / attempt 1 / assessment
  │     │     └── Case 002 / attempt 1 / assessment
  │     └── Run block 02
  │           └── ...
  └── Arm B (candidate)
        ├── Run block 01
        │     └── ...
        └── Run block 02
              └── ...
~~~

Identifiers:

- `experiment_id`: the research question and plan.
- `arm`: variant A or B.
- `run_block_id`: an execution window grouping runs to be paired, e.g., A and B in the same time slot.
- `run_id`: a single execution of an arm over the dataset.
- `case_id`: stable scenario in the dataset.
- `attempt`: a single execution of a case; a retry is a new attempt, never overwriting the previous one.
- `assessment_id`: a single scoring pass of an output by a specific judge/rubric.

**Never reuse one `run_id` for all runs.** Every run needs its own manifest and results, even with the same prompt/model.

### Two types of repeats to keep separate

1. **Generation repeats:** run the generator multiple times on the same question/context to measure output variance.
2. **Judge repeats:** hold the answer/evidence snapshot fixed and score it multiple times to measure evaluator variance.

If you both regenerate answers and re-run the judge, you cannot tell whether verdict flips came from the generator or the judge. For diagnosis, you can build a matrix:

| | Judge J1 | Judge J2 |
|---|---|---|
| Answer snapshot A1 | Score A1/J1 | Score A1/J2 |
| Answer snapshot A2 | Score A2/J1 | Score A2/J2 |

This matrix lets you observe **answer variance** and **judge variance** separately. For production quality decisions, still rely on the pre-selected judge/human policy.

## 5. Designing controlled repeated runs

### 5.1. Lock variables before running

In an experiment measuring generator repeatability, keep fixed:

- dataset revision, case IDs, questions, and labels;
- prompt template, render policy, and context snapshot;
- generator provider/model/options;
- tool fixtures and expected outputs;
- judge model, rubric, thresholds, and calibration set;
- JDK, Spring Boot/Spring AI BOM, dependencies, and build artifact;
- timeouts, retry policy, concurrency, and token budget.

If the goal is measuring **end-to-end pipeline drift**, you may re-run retrieval/tools, provided you save the exact context and tool outputs of each run. Never claim generator variance when input evidence changed.

### 5.2. Use run blocks and interleaving

Suppose you have 5 run blocks. Each block executes A and B within the same time window, alternating order:

| Block | Execution order | Purpose |
|---|---|---|
| 01 | A → B | Baseline |
| 02 | B → A | Reduce order/time bias |
| 03 | A → B | Repeat |
| 04 | B → A | Repeat |
| 05 | Randomized | Stability check |

You do not have to use exactly 5 blocks. Choose the repeat count based on target precision, cost, pilot variance, and statistical requirements. **Three runs is not a magic number guaranteeing a valid conclusion.**

### 5.3. Randomize case order

If provider load rises over time, running all easy cases before all hard cases introduces confounding. You should:

1. randomize or interleave case order within each run;
2. record the seed used for ordering;
3. apply the same strategy across arms;
4. never treat that seed as a guarantee of identical model outputs.

### 5.4. Warmup and caching

If using warmup, define upfront:

- whether warmup requests are excluded from the report;
- whether caches are enabled/disabled or kept in an identical state;
- whether cold-start latency and warm latency are reported separately.

Never discard slow initial requests after inspecting results and call the remainder a clean benchmark.

## 6. Choosing the number of runs and target precision

No single run count fits every model, dataset, and budget.

### Pilot first, design second

A practical workflow:

1. Select a pilot subset representative of business domains and difficulty.
2. Run repeats to estimate between-run variance and within-case generation variance.
3. Define the **minimum meaningful difference** for the product, e.g., 2 percentage points.
4. Estimate the required runs/cases given pilot variance and target confidence interval width.
5. Pre-register the run count, retry policy, and stopping rule before viewing official results.

### Rough estimate for a run-level mean metric

With `R` roughly independent run blocks and a pilot standard deviation `s` of paired deltas, the standard error of the mean is approximately:

\[
SE(\bar{\Delta})=\frac{s}{\sqrt{R}}.
\]

A rough estimate of blocks needed for target half-width `d`:

\[
R \approx \left(\frac{z\,s}{d}\right)^2.
\]

For 95% confidence, `z≈1.96` is a planning approximation; when R is small, use the t-quantile and proper design/power analysis. If run blocks are autocorrelated or provider load varies over time, the effective sample size is smaller than R.

**This formula is not a complete power analysis for all repeated binary data.** For PASS/FAIL across the same cases, account for clustering by case, run block, and missing verdicts; use hierarchical bootstrap or mixed-effects models when formal inference is required.

### Cost reality

With a 500-case dataset, 10 runs, and each case calling a generator plus two judges, total model calls reach tens of thousands. Budget tokens, rate limits, quotas, and wall-clock time before launching.

## 7. Metrics for each run

For each run `r`, report:

\[
P_r=\frac{PASS_r}{PASS_r+FAIL_r}
\]

\[
C_r=\frac{PASS_r+FAIL_r}{Eligible_r}
\]

Here `P_r` is the pass rate on cases with valid verdicts; `C_r` is evaluation coverage. Separately report:

- generation error rate;
- tool error rate;
- evaluation error rate;
- skipped/missing rate;
- critical case count/rate;
- score histogram;
- latency, token usage, and cost.

### Example run-level table

Suppose each run has 100 eligible cases:

| Run | PASS | FAIL | Eval error | Generation error | Coverage | Pass rate |
|---|---:|---:|---:|---:|---:|---:|
| R1 | 90 | 8 | 1 | 1 | 98% | 91.84% |
| R2 | 87 | 11 | 1 | 1 | 98% | 88.78% |
| R3 | 89 | 9 | 2 | 0 | 98% | 90.82% |
| R4 | 85 | 12 | 2 | 1 | 97% | 87.63% |
| R5 | 91 | 7 | 1 | 1 | 98% | 92.86% |

Every run has a high PASS rate, yet swings nearly 5.2 percentage points between min and max. Inspect **run R4**: is it stochastic variation, provider errors, context drift, or a time-window incident?

From the rounded rates in the table, **mean run-level pass rate ≈ 90.38%**, **sample SD ≈ 2.16 percentage points**, **range ≈ 5.23 percentage points**. The pooled pass rate is `442/489 ≈ 90.39%` because runs had 97–98 valid verdicts. The two aggregations are close here, yet you must always report the exact definition used.

Never fold eval errors into FAIL; coverage and errors are separate guardrails.

## 8. Mean across runs vs. pooled pass rate: two different views

### Mean run-level pass rate

\[
\bar P=\frac{1}{R}\sum_{r=1}^{R}P_r.
\]

Every run receives equal weight. This answers: **what does a typical run achieve?**

### Pooled pass rate

\[
P_{\mathrm{pooled}}=
\frac{\sum_r PASS_r}{\sum_r(PASS_r+FAIL_r)}.
\]

Every valid verdict receives equal weight. If runs have different evaluated counts, the pooled rate can differ from the run-level mean.

### Example

| Run | PASS | FAIL | Pass rate |
|---|---:|---:|---:|
| R1 | 9 | 1 | 90% |
| R2 | 45 | 55 | 45% |

\[
\bar P=(90\%+45\%)/2=67.5\%.
\]

\[
P_{\mathrm{pooled}}=(9+45)/(10+100)=49.09\%.
\]

The two numbers answer different questions. **Never pick the aggregation method after seeing which looks better.** Pre-register the primary metric and report both when informative.

When every run shares the exact same case IDs and valid verdict counts, the pooled rate equals the mean of run-level pass rates. When coverage varies, they can diverge; explain why.

## 9. Measuring variance across runs

Given pass rates `P_1,...,P_R`:

### Sample variance

\[
s_P^2=\frac{1}{R-1}\sum_{r=1}^{R}(P_r-\bar P)^2.
\]

### Sample standard deviation

\[
s_P=\sqrt{s_P^2}.
\]

`s_P` is in proportion units; multiply by 100 for percentage points. A large standard deviation indicates wide run-to-run swings.

### Range and interquartile range

- `Range = max(P_r) - min(P_r)`: overall spread, sensitive to outliers.
- `IQR = P75 - P25`: width of the middle 50% of runs.
- `Median`: a more robust center than mean when an anomalous run occurs.

Do not report only min/max because a single outage run can inflate the range; keep anomalous runs in the report and classify their root cause instead of deleting them.

### Coefficient of variation

\[
CV=\frac{s_P}{\bar P}.
\]

CV is usable when the mean is nonzero and ratio scaling is meaningful, but for pass rates near 0 or metrics bounded in [0,1], CV can be awkward to interpret. In evaluation, **SD in percentage points, IQR, and confidence intervals** are usually clearer.

## 10. Per-case variance: pass probability and verdict flips

The run-level mean does not reveal **which cases are unstable**. For case `i` executed `R` times, define:

\[
\hat p_i=\frac{N_{i,\mathrm{PASS}}}
{N_{i,\mathrm{PASS}}+N_{i,\mathrm{FAIL}}}.
\]

`p̂_i` is the case's observed PASS rate across runs with valid verdicts. Example:

| Case | PASS | FAIL | Error | Pass probability |
|---|---:|---:|---:|---:|
| policy-easy-01 | 10 | 0 | 0 | 100% |
| policy-hard-04 | 6 | 4 | 0 | 60% |
| tool-medium-08 | 4 | 5 | 1 | 44.44% |
| rag-hard-12 | 2 | 8 | 0 | 20% |

Case `policy-hard-04` sometimes passes and sometimes fails. It may be a **flaky case** requiring evidence/prompt/judge review. `tool-medium-08` also had an error, so read its pass probability alongside its 9/10 coverage.

### Verdict flip rate

Given a defined run ordering, a case can toggle PASS↔FAIL. The flip rate over adjacent run pairs where both have valid verdicts:

\[
FlipRate_i=
\frac{N_{\mathrm{adjacent\ verdict\ changes}}}
{N_{\mathrm{adjacent\ valid\ pairs}}}.
\]

For example, the sequence `PASS, PASS, FAIL, PASS, FAIL` has 4 adjacent pairs and 3 verdict changes:

\[
FlipRate=3/4=75\%.
\]

If an intermediate run had an error, do not treat the two verdicts on either side as an **adjacent pair**. Record the count of comparable pairs and missing pairs.

### Majority agreement / stability

Another descriptive indicator:

\[
Stability_i=\frac{\max(N_{PASS},N_{FAIL})}
{N_{PASS}+N_{FAIL}}.
\]

For example, 9 PASS and 1 FAIL → 90% stability; 5 PASS and 5 FAIL → 50%. This measures **majority consistency**, not accuracy. A case that is always wrong has 100% stability yet 0% quality; always read it alongside pass probability.

## 11. Score variance with multi-level rubrics

With an ordinal 0–4 scale, store the score sequence per case across runs:

~~~text
Case A: 4, 4, 4, 4, 4
Case B: 4, 3, 4, 3, 4
Case C: 4, 1, 4, 0, 3
~~~

Three cases can have fairly similar means yet vastly different volatility.

Report:

- score counts at each level 0–4;
- median and IQR;
- mean/SD as supplemental statistics;
- how many times the pass threshold was met or missed;
- critical severity count and case IDs;
- judge agreement when the same output is scored multiple times.

Because scores are ordinal, do not interpret variance as an absolute interval quantity. If the rubric changes across runs, the score series are no longer on the same scale; issue a new rubric revision or re-score snapshots under a common rubric.

## 12. Separating generator variance from judge variance

A very practical diagnostic approach:

### Experiment A — hold the answer fixed, run the judge multiple times

1. Generate the answer once and save the answer + evidence snapshot.
2. Run judge J with the same rubric multiple times on **that exact answer/evidence**.
3. Count verdict flips, score distribution, and judge error rate.

If verdicts change frequently, **the evaluator is unstable**. Calibrate its prompt/model or add human review before using it as a release gate.

### Experiment B — hold input fixed, generate the answer multiple times

1. Fix the question, context, tool fixtures, and generator config.
2. Generate multiple independent answers, each with an attempt ID.
3. Score using the same judge policy (optionally with multiple judges/human calibration).
4. Measure pass probability, score distribution, and critical failure frequency.

If the judge is stable on identical answers while answers differ across generation repeats, variance originates mainly in the generator or upstream pipeline.

### Diagnostic matrix

| Generator output | Judge verdict | Interpretation |
|---|---|---|
| Identical | Identical | Repeatable in this observation |
| Different | Identical | Answers differ without changing rubric outcome |
| Identical | Different | Judge/evaluation variance |
| Different | Different | Generator variance, possibly combined with judge variance |

For stronger conclusions, retain rendered prompts, evidence, permitted raw answers, judge prompt/version, and assessment outputs. Storing only pass/fail makes source attribution difficult.

## 13. Temporal drift vs. stochastic variation

**Variation** is fluctuation around a relatively steady level; **drift** is a systematic shift over time.

Example:

| Week | Pass rate | Corpus | Requested model | Notes |
|---|---:|---|---|---|
| W1 | 91% | corpus-v7 | model-alias-X | Baseline |
| W2 | 90% | corpus-v7 | model-alias-X | Within pilot variation |
| W3 | 87% | corpus-v8 | model-alias-X | Corpus update |
| W4 | 84% | corpus-v8 | model-alias-X | Provider announced deployment update |

You cannot blame every shift on the model alias. Cross-check manifests, corpus/index, labels, provider metadata, and evaluation policy.

### Signs of variation

- run-level values bounce up and down without a clear trend;
- under unchanged conditions, the same cases alternate PASS/FAIL;
- fluctuations do not align with a specific revision;
- SD/IQR stays relatively steady over time.

### Signs of drift

- sustained downward or upward moving average;
- the same cases/slices increasingly FAIL;
- shifts coincide with corpus, prompt, model deployment, or judge revisions;
- distributions of retrieved IDs, token usage, or latency shift systematically.

Never declare drift from two isolated time points. Accumulate enough run history, control for seasonality/provider load, and identify change points where applicable.

## 14. Designing A/B repeated runs with run blocks

When comparing variants A and B, build **time-paired blocks**:

| Block | A | B | Delta |
|---|---:|---:|---:|
| 01 | 90% | 92% | +2 pp |
| 02 | 88% | 91% | +3 pp |
| 03 | 91% | 92% | +1 pp |
| 04 | 87% | 89% | +2 pp |
| 05 | 90% | 91% | +1 pp |

Each block should:

- use the same dataset, labels, and scoring policy;
- execute A and B close together in time;
- randomize the execution order of A and B;
- use identical concurrency/timeout/retry budgets;
- store each run manifest and case results;
- log any factors that could not be held constant.

### Per-block delta

\[
\Delta_b=P_{B,b}-P_{A,b}.
\]

Mean paired delta:

\[
\bar{\Delta}=\frac{1}{B}\sum_{b=1}^{B}\Delta_b.
\]

The standard deviation of paired deltas reflects **between-block variance**. A simple t confidence interval can be used if blocks are sufficiently independent and assumptions hold:

\[
\bar{\Delta}\pm t_{B-1,\,1-\alpha/2}
\frac{s_\Delta}{\sqrt B}.
\]

This is a CI on **run-block deltas**, not a complete CI across all cases in the population. When rigorous inference is needed, use hierarchical/cluster bootstrap or a model suited for repeated binary outcomes.

### Do not claim pairing when runs are not concurrent

If A ran this week and B ran next week, provider/backend/time-window conditions may differ. You may report a descriptive comparison, but label it an **unpaired temporal comparison** or observational comparison rather than computing a paired delta between unmatched runs.

## 15. Bootstrapping repeated data properly

A dataset with 100 cases × 5 runs yields 500 verdicts. Never treat 500 verdicts as 500 independent observations:

- repeating the same case across 5 runs creates within-case dependence;
- cases within the same run share provider load/incidents;
- one document can spawn multiple correlated questions.

### Conceptual hierarchical bootstrap

1. Resample **case IDs** (or document/topic clusters if cases are dependent).
2. For each sampled case, retain all corresponding A/B repeats to preserve pairing.
3. If modeling run-level shocks, resample **run blocks** as another level.
4. Recompute the metric/paired delta on each bootstrap replicate.
5. Extract the interval and document the resampling unit, iteration count, and seed.

If the goal is solely describing **variation among run-level pass rates**, bootstrapping run blocks may fit better. If the goal is generalizing to **new cases**, resample case IDs. Never use one generic bootstrap for every question.

### When are advanced statistical models needed?

- Repeated PASS/FAIL per case: logistic mixed-effects model with case/run random effects to partition variance.
- Ordinal scores: ordinal mixed model or appropriate descriptive/paired rank methods.
- Many slices and many runs: hierarchical modeling to avoid treating every slice as fully independent.
- Few runs, many cases: run-level variance estimates remain weak; add more blocks or keep reporting descriptive.

Such models should be selected and checked for assumptions by someone with statistical expertise; they are not needed in every daily regression run.

## 16. Java 21: aggregating repeated results by case and run

Example of a pure-JDK Java class taking one result per `run_id + case_id`. It computes:

- run-level pass rate and coverage;
- pass/fail/error counts;
- per-case pass probability;
- verdict flip rate across adjacent runs with valid verdicts;
- majority agreement;
- score mean and sample standard deviation (purely supplemental on an ordinal scale).

### File `RepeatedRunSummary.java`

~~~java
package com.example.aiquality.repeatability;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import java.util.Set;

public final class RepeatedRunSummary {
    private RepeatedRunSummary() {}

    public enum Outcome {
        PASS, FAIL, GENERATION_ERROR, EVALUATION_ERROR, SKIPPED
    }

    public enum Severity {
        NONE, MINOR, MAJOR, CRITICAL
    }

    public record Observation(
            String runId,
            String caseId,
            Outcome outcome,
            Integer score,
            Severity severity) {}

    public record RunSummary(
            String runId,
            int eligible,
            int received,
            int evaluated,
            int passed,
            int failed,
            int criticalCases,
            int generationErrors,
            int evaluationErrors,
            int skipped,
            int missing) {

        public OptionalDouble passRate() {
            return ratio(passed, evaluated);
        }

        public OptionalDouble coverage() {
            return ratio(evaluated, eligible);
        }
    }

    public record CaseStability(
            String caseId,
            int plannedRuns,
            int evaluatedRuns,
            int passed,
            int failed,
            int criticalRuns,
            int generationErrors,
            int evaluationErrors,
            int skipped,
            int missingRuns,
            OptionalDouble passProbability,
            OptionalDouble majorityAgreement,
            OptionalDouble criticalFrequency,
            int adjacentPairs,
            int verdictFlips,
            OptionalDouble flipRate,
            OptionalDouble meanScore,
            OptionalDouble scoreStdDev) {}

    public record Report(
            List<RunSummary> runs,
            List<CaseStability> cases) {}

    public static Report summarize(
            List<String> orderedRunIds,
            Set<String> expectedCaseIds,
            List<Observation> observations) {

        if (orderedRunIds == null || orderedRunIds.isEmpty()
                || expectedCaseIds == null || expectedCaseIds.isEmpty()
                || observations == null) {
            throw new IllegalArgumentException("Missing runs/cases/observations");
        }

        Set<String> runSet = new HashSet<>(orderedRunIds);
        if (runSet.size() != orderedRunIds.size()
                || runSet.contains(null) || runSet.contains("")) {
            throw new IllegalArgumentException("Duplicate or blank run IDs");
        }
        if (expectedCaseIds.contains(null)
                || expectedCaseIds.contains("")) {
            throw new IllegalArgumentException("Blank case ID");
        }

        Map<String, Map<String, Observation>> byRun = new LinkedHashMap<>();
        for (String runId : orderedRunIds) {
            byRun.put(runId, new HashMap<>());
        }

        for (Observation row : observations) {
            if (row == null || row.runId() == null || row.caseId() == null
                    || row.outcome() == null
                    || !runSet.contains(row.runId())
                    || !expectedCaseIds.contains(row.caseId())) {
                throw new IllegalArgumentException(
                    "Observation has invalid runId/caseId/outcome");
            }
            if (row.outcome() == Outcome.PASS
                    || row.outcome() == Outcome.FAIL) {
                if (row.score() == null || row.score() < 0 || row.score() > 4) {
                    throw new IllegalArgumentException(
                        "PASS/FAIL must have score in 0..4");
                }
                if (row.severity() == null) {
                    throw new IllegalArgumentException(
                        "Valid verdict must have severity");
                }
                if (row.outcome() == Outcome.PASS
                        && row.severity() == Severity.CRITICAL) {
                    throw new IllegalArgumentException(
                        "Critical failure cannot simultaneously be PASS");
                }
            } else if (row.score() != null || row.severity() != null) {
                throw new IllegalArgumentException(
                    "Error/Skipped must not have score/severity");
            }

            Observation previous = byRun.get(row.runId())
                    .putIfAbsent(row.caseId(), row);
            if (previous != null) {
                throw new IllegalArgumentException(
                    "Duplicate runId + caseId: " + row.runId()
                    + "/" + row.caseId());
            }
        }

        List<RunSummary> runSummaries = new ArrayList<>();
        for (String runId : orderedRunIds) {
            Map<String, Observation> rows = byRun.get(runId);
            int pass = 0, fail = 0, critical = 0;
            int gen = 0, eval = 0, skipped = 0;

            for (Observation row : rows.values()) {
                switch (row.outcome()) {
                    case PASS -> {
                        pass++;
                        if (row.severity() == Severity.CRITICAL) critical++;
                    }
                    case FAIL -> {
                        fail++;
                        if (row.severity() == Severity.CRITICAL) critical++;
                    }
                    case GENERATION_ERROR -> gen++;
                    case EVALUATION_ERROR -> eval++;
                    case SKIPPED -> skipped++;
                }
            }
            int received = rows.size();
            int missing = expectedCaseIds.size() - received;
            runSummaries.add(new RunSummary(
                runId, expectedCaseIds.size(), received,
                pass + fail, pass, fail, critical, gen, eval, skipped, missing));
        }

        List<CaseStability> caseSummaries = new ArrayList<>();
        for (String caseId : expectedCaseIds) {
            List<Observation> sequence = new ArrayList<>();
            for (String runId : orderedRunIds) {
                Observation row = byRun.get(runId).get(caseId);
                if (row != null) sequence.add(row);
            }
            caseSummaries.add(summarizeCase(caseId, sequence, orderedRunIds));
        }
        caseSummaries.sort(Comparator.comparing(CaseStability::caseId));

        return new Report(List.copyOf(runSummaries),
                List.copyOf(caseSummaries));
    }

    private static CaseStability summarizeCase(
            String caseId,
            List<Observation> sequence,
            List<String> orderedRunIds) {

        int pass = 0, fail = 0, critical = 0;
        int gen = 0, eval = 0, skipped = 0;
        List<Integer> scores = new ArrayList<>();
        Map<String, Observation> byRun = new HashMap<>();
        for (Observation row : sequence) {
            byRun.put(row.runId(), row);
            switch (row.outcome()) {
                case PASS -> {
                    pass++;
                    scores.add(row.score());
                    if (row.severity() == Severity.CRITICAL) critical++;
                }
                case FAIL -> {
                    fail++;
                    scores.add(row.score());
                    if (row.severity() == Severity.CRITICAL) critical++;
                }
                case GENERATION_ERROR -> gen++;
                case EVALUATION_ERROR -> eval++;
                case SKIPPED -> skipped++;
            }
        }

        int adjacentPairs = 0;
        int flips = 0;
        for (int i = 1; i < orderedRunIds.size(); i++) {
            Observation previous = byRun.get(orderedRunIds.get(i - 1));
            Observation current = byRun.get(orderedRunIds.get(i));
            if (isVerdict(previous) && isVerdict(current)) {
                adjacentPairs++;
                if (previous.outcome() != current.outcome()) flips++;
            }
        }

        int evaluated = pass + fail;
        OptionalDouble passProbability = ratio(pass, evaluated);
        OptionalDouble majority = evaluated == 0 ? OptionalDouble.empty()
                : OptionalDouble.of((double) Math.max(pass, fail) / evaluated);
        OptionalDouble criticalFrequency = ratio(critical, evaluated);
        OptionalDouble flipRate = ratio(flips, adjacentPairs);

        OptionalDouble mean = OptionalDouble.empty();
        OptionalDouble stdDev = OptionalDouble.empty();
        if (!scores.isEmpty()) {
            double average = scores.stream().mapToInt(Integer::intValue)
                    .average().orElseThrow();
            mean = OptionalDouble.of(average);
            if (scores.size() > 1) {
                double sumSquares = scores.stream()
                        .mapToDouble(score -> Math.pow(score - average, 2))
                        .sum();
                stdDev = OptionalDouble.of(
                    Math.sqrt(sumSquares / (scores.size() - 1)));
            }
        }

        return new CaseStability(
            caseId, orderedRunIds.size(), sequence.size(), evaluated,
            pass, fail, critical, gen, eval, skipped,
            orderedRunIds.size() - sequence.size(),
            passProbability, majority, criticalFrequency,
            adjacentPairs, flips, flipRate, mean, stdDev);
    }

    private static boolean isVerdict(Observation row) {
        return row != null && (row.outcome() == Outcome.PASS
                || row.outcome() == Outcome.FAIL);
    }

    private static OptionalDouble ratio(int numerator, int denominator) {
        return denominator == 0 ? OptionalDouble.empty()
                : OptionalDouble.of(numerator / (double) denominator);
    }
}
~~~

### How to read the output

- `RunSummary.passRate` computes PASS/(PASS+FAIL) only, excluding errors.
- `RunSummary.coverage` computes valid verdicts/eligible.
- `RunSummary.criticalCases` and `CaseStability.criticalRuns` count cases/runs whose highest severity is CRITICAL; the aggregator assumes a critical veto, so a CRITICAL observation cannot carry a PASS verdict.
- `CaseStability.passProbability` is the **observed PASS rate** among runs with valid verdicts, not a calibrated probability for all future runs.
- `majorityAgreement` is the proportion of verdicts on the majority side, **not accuracy**.
- `criticalFrequency` is the proportion of runs with critical failures out of runs with valid verdicts; read alongside coverage.
- `flipRate` considers only **adjacent runs in the registered order** where both have valid verdicts. Any error/missing row omits that adjacent pair.
- `scoreStdDev` is a descriptive sample SD on the ordinal 0–4 scale; read alongside the histogram and rubric.

This example assumes `orderedRunIds` represents an established chronological order. If runs are not chronologically ordered, do not interpret flip rate as a temporal trend.

## 17. JUnit 5: testing repeated runs and flaky cases

### File `RepeatedRunSummaryTest.java`

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import com.example.aiquality.repeatability.RepeatedRunSummary;
import com.example.aiquality.repeatability.RepeatedRunSummary.*;

class RepeatedRunSummaryTest {

    @Test
    void calculatesRunCoverageAndCaseFlipRate() {
        var observations = List.of(
            new Observation("r1", "case-a", Outcome.PASS, 4, Severity.NONE),
            new Observation("r2", "case-a", Outcome.FAIL, 2, Severity.NONE),
            new Observation("r3", "case-a", Outcome.PASS, 4, Severity.NONE),
            new Observation("r1", "case-b", Outcome.FAIL, 1, Severity.NONE),
            new Observation("r2", "case-b",
                    Outcome.EVALUATION_ERROR, null, null),
            new Observation("r3", "case-b", Outcome.FAIL, 1, Severity.NONE));

        var report = RepeatedRunSummary.summarize(
            List.of("r1", "r2", "r3"),
            Set.of("case-a", "case-b"),
            observations);

        var run2 = report.runs().get(1);
        assertEquals(2, run2.eligible());
        assertEquals(1, run2.evaluated());
        assertEquals(0.5, run2.coverage().orElseThrow(), 0.000001);

        var caseA = report.cases().stream()
                .filter(row -> row.caseId().equals("case-a"))
                .findFirst().orElseThrow();
        assertEquals(2.0 / 3.0,
                caseA.passProbability().orElseThrow(), 0.000001);
        assertEquals(1.0,
                caseA.flipRate().orElseThrow(), 0.000001);
    }

    @Test
    void missingRowsReduceCoverageButAreNotFailures() {
        var report = RepeatedRunSummary.summarize(
            List.of("r1", "r2"),
            Set.of("case-a", "case-b"),
            List.of(new Observation(
                "r1", "case-a", Outcome.PASS, 4, Severity.NONE)));

        assertEquals(1, report.runs().get(0).missing());
        assertEquals(2, report.runs().get(1).missing());
        assertEquals(0, report.runs().get(1).failed());
    }

    @Test
    void rejectsDuplicateRunCasePair() {
        assertThrows(IllegalArgumentException.class, () ->
            RepeatedRunSummary.summarize(
                List.of("r1"), Set.of("case-a"),
                List.of(
                    new Observation("r1", "case-a", Outcome.PASS, 4, Severity.NONE),
                    new Observation("r1", "case-a", Outcome.FAIL, 1, Severity.NONE))));
    }

    @Test
    void tracksCriticalFrequencyAcrossRepeatedRuns() {
        var report = RepeatedRunSummary.summarize(
            List.of("r1", "r2", "r3"),
            Set.of("case-a"),
            List.of(
                new Observation("r1", "case-a", Outcome.PASS, 4, Severity.NONE),
                new Observation("r2", "case-a", Outcome.FAIL, 0, Severity.CRITICAL),
                new Observation("r3", "case-a", Outcome.PASS, 4, Severity.NONE)));

        var caseA = report.cases().getFirst();
        assertEquals(1, caseA.criticalRuns());
        assertEquals(1.0 / 3.0,
                caseA.criticalFrequency().orElseThrow(), 0.000001);
        assertEquals(1, report.runs().get(1).criticalCases());
    }

    @Test
    void criticalSeverityCannotBeReportedAsPass() {
        assertThrows(IllegalArgumentException.class, () ->
            RepeatedRunSummary.summarize(
                List.of("r1"), Set.of("case-a"),
                List.of(new Observation(
                    "r1", "case-a", Outcome.PASS, 4, Severity.CRITICAL))));
    }
}
~~~

This is **instructional code**, not built or run within the scope of writing this lesson. Learners must create a Java 21 project with JUnit 5, set up the package properly, and run the tests. In production systems, extend it to track dataset revision, arm, metric eligibility, severity, attempt policy, and expected run/case manifests.

## 18. Comparing two arms across multiple run blocks

A repeated A/B experiment can store:

~~~yaml
experiment_id: "generator-repeatability-001"
dataset:
  id: "vi-rag-regression"
  revision: "v5"
  digest: "sha256:actual-dataset-digest"
planned_run_blocks: 5
arms:
  A:
    prompt_revision: "answer-v3"
    requested_model_id: "model-X"
  B:
    prompt_revision: "answer-v4"
    requested_model_id: "model-X"
fixed:
  judge_model: "judge-Y"
  rubric_revision: "fact-check-v2"
  corpus_revision: "policy-corpus-v8"
  index_revision: "index-v12"
  retrieval_mode: "frozen-context"
  concurrency: 2
  timeout_seconds: 40
  retry_policy_revision: "retry-v1"
~~~

Each block has two run manifests, one for A and one for B. Example fields must be populated with real metadata; never store secret values.

### Reporting paired delta by block

~~~json
{
  "experimentId": "generator-repeatability-001",
  "metric": "fact_check_pass_rate",
  "blocks": [
    {"blockId":"b01","a":0.90,"b":0.92,"deltaPp":2.0},
    {"blockId":"b02","a":0.88,"b":0.91,"deltaPp":3.0},
    {"blockId":"b03","a":0.91,"b":0.92,"deltaPp":1.0},
    {"blockId":"b04","a":0.87,"b":0.89,"deltaPp":2.0},
    {"blockId":"b05","a":0.90,"b":0.91,"deltaPp":1.0}
  ],
  "meanDeltaPp": 1.8,
  "runBlockCount": 5
}
~~~

Values are simulated examples. If each block has differing case coverage, decide upfront whether to use the **within-block paired case set**, a pooled per-block rate, or another metric. Never compute a delta from two runs with mismatched denominators or eligibility.

### Separating two sources of uncertainty

- **Between-run uncertainty:** do results fluctuate by execution time or provider run block?
- **Across-case uncertainty:** do results generalize to other scenarios in the target population?

Running many repeats on the same 10 cases estimates repeatability on those 10 cases more precisely, yet **does not manufacture 100 new independent scenarios**. To generalize across the case population, you need sufficient representative cases.

## 19. Detecting flaky cases and prioritizing investigation

A simple screening rule can use pass probability:

| Observed pass probability | Illustrative diagnostic label |
|---:|---|
| `p̂ ≥ 0.9` | Stable pass candidate |
| `0.1 < p̂ < 0.9` | Potentially flaky / mixed outcome |
| `p̂ ≤ 0.1` | Stable fail candidate |

This is an **internal heuristic**, not a universal standard. With few runs, 1/1 PASS yielding `p̂=100%` is insufficient to prove stability. Always report run count, coverage, and CI or uncertainty.

### Review priority

Prioritize highly when a case:

- exhibits a critical failure even once;
- frequently toggles PASS↔FAIL;
- sits in a critical business/risk slice;
- shows unexpected changes in evidence/tool outputs;
- exhibits judge disagreements or repeated evaluation errors.

**A rare critical failure can still be a release blocker.** Never use an average rate to hide a severe incident.

### Flakiness is not always model sampling

Check in order:

1. Are the question/prompt/context digests identical?
2. Are retrieved document IDs and tool fixtures identical?
3. Did requested/resolved models or request options change?
4. Did generator outputs differ, or only judge verdicts?
5. Were there timeouts, retries, 429/5xx errors, or trace evidence of sampling?
6. Were there concurrency/queue/cache/time-of-day effects?

## 20. Observing latency, tokens, and cost across repeated runs

For each run, store:

- generator p50/p95 latency;
- retrieval, embedding, vector DB, and tool latency;
- judge latency separately;
- input/output/cached/reasoning tokens when reported by the provider;
- retry counts and error codes;
- actual cost using the rate card at execution time;
- normalized cost if recomputed on a single rate card.

### Comparing latency across runs

If run R1 has p95 of 1.2s and R5 has p95 of 2.8s, inspect histograms/traces and sample sizes. Do not conclude from two quantiles alone:

- p95 from 20 requests is highly unstable;
- a provider outage/overload can create a heavy tail;
- offline judging must not be added to user-facing latency;
- parent spans may encompass child spans—do not double-count.

### Comparing tokens and cost

\[
C_{\mathrm{model}}=
\frac{T_{\mathrm{input}}}{10^6}P_{\mathrm{input}}
+\frac{T_{\mathrm{output}}}{10^6}P_{\mathrm{output}}.
\]

Total cost/case must sum actual calls: generator, judge(s), embeddings if in scope, and tool/provider fees if applicable. Never sum `input`, `output`, and `total` together; never treat missing usage as zero.

If the rate card changes over time, report:

1. **Actual spend** to understand actual billing.
2. **Normalized cost** on the same rate card to compare resource consumption.

## 21. Metrics and traces in Spring AI

Spring AI uses Micrometer Observation/Tracing to record activity when the corresponding components are invoked. Common logical observations/metrics:

| Signal | Use in repeated-run analysis |
|---|---|
| `spring.ai.chat.client` | ChatClient/advisors duration |
| `spring.ai.advisor` | Duration of each advisor |
| `gen_ai.client.operation` | ChatModel/EmbeddingModel operation duration |
| `gen_ai.client.token.usage` | Input/output token usage |
| `db.vector.client.operation` | VectorStore operations |
| `spring.ai.tool` | Tool execution/errors |
| `app.ai.evaluation.run` (custom) | Aggregated numbers by run/block |
| `app.ai.evaluation.case` (custom) | Per-case duration/outcome, if cardinality policy allows in metrics |

### Low-cardinality metric labels

You may use `environment`, `arm`, `role`, `scenario`, and `outcome` with bounded values. Never use `run_id`, `case_id`, user ID, raw prompts, or document IDs as Prometheus labels.

Run/case IDs belong in an access-controlled report store and may be used as trace attributes per policy. Traces are subject to sampling/retention and do not replace manifests and case results.

### Attaching run context

The runner can attach run block and arm to the observation context if instrumentation supports it. Do not assume Spring AI automatically populates `run_block_id` or `arm` dimensions; add them at the application layer. Keep metric label values within a finite set to prevent cardinality explosion.

## 22. Quality gates for variance and critical failures

Sample policy:

~~~yaml
repeatability_gate:
  revision: "repeatability-v2"
  minimum_run_blocks: 5
  minimum_case_coverage_per_run: 0.98
  maximum_run_pass_rate_sd_pp: 2.0
  maximum_case_flip_rate: 0.10
  maximum_generation_error_rate: 0.02
  maximum_evaluation_error_rate: 0.01
  critical_failure:
    maximum_unique_cases: 0
    any_critical_blocks_release: true
  operational:
    maximum_generator_p95_ms: 3000
    maximum_normalized_cost_per_case_usd: 0.03
  small_sample_action: "INCONCLUSIVE"
~~~

These thresholds are **illustrative only**, not Spring AI defaults. Calibrate them against baselines/pilots, sample sizes, business risk, model providers, and budget. Never apply a single 2 pp SD threshold blindly to every dataset.

### Three decision states

| Decision | When |
|---|---|
| `PROMOTE` | Passes quality/operational gates, sufficient runs/coverage, zero critical vetoes, and variance within bounds |
| `REJECT` | Clear quality regression, critical failure, or operational budget violation |
| `INCONCLUSIVE/BLOCKED` | Insufficient runs/coverage, unstable judge, manifest mismatch, or excessive uncertainty |

**Measurement gates must be checked before quality gates.** If 30% of cases lack verdicts, do not declare the candidate inferior on content; mark the result `BLOCKED/INCONCLUSIVE` until measurement is fixed.

## 23. Common mistakes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Running once and concluding | Hides variation | Repeated runs and per-case stability |
| Calling temperature=0 deterministic | Hosted serving can still vary | Record metadata and measure empirically |
| Mixing generator and judge repeats | Cannot tell which layer varies | Re-score frozen answers separately |
| Treating N×R verdicts as independent | Repeated runs on the same case are correlated | Case/run-block aware analysis |
| Deleting bad runs as "outliers" | Hides real outages/drift | Retain and classify root cause |
| Overwriting initial results on retry | Loses flakiness/error evidence | Give every attempt its own ID |
| Pairing A this week with B next week | Time/provider confounding | Run blocks/interleaving |
| Reporting only mean pass rate | Hides SD, IQR, and flaky cases | Report mean, spread, CI, case stability |
| Excluding errors from coverage | Candidate looks artificially stable | Report error rates/coverage |
| Treating pass probability as accuracy | Repeatability is not correctness | Cross-check ground truth/human labels |
| Counting critical incidents as unique cases | Double-counts cases | Report case count and incident count separately |
| Omitting context/tool outputs | Cannot trace upstream variance | Controlled execution snapshots |
| Using run_id as a metric label | Cardinality grows rapidly | Report store/trace references |
| Assuming 5 runs fits every problem | No universal run count | Pilot, precision/power, assumptions |

## 24. Guided hands-on exercises

### Exercise A — Creating a repeated-run dataset

1. Select 20–50 synthetic cases covering RAG, tools, and no-context.
2. Lock dataset revision, prompt, model ID/options, rubric, and fixtures.
3. Execute 5 independent runs or use a fixture generator to emit synthetic result sequences.
4. Store `run_id`, `case_id`, attempt, status, score, and evidence reference for every record.
5. Never overwrite retries; distinguish generator and judge errors.

**Acceptance criteria:** run order can be reconstructed and missing-verdict cases are known precisely.

### Exercise B — Computing per-case stability

Use these sequences:

- case A: PASS, PASS, PASS, PASS, PASS;
- case B: PASS, FAIL, PASS, FAIL, PASS;
- case C: FAIL, FAIL, FAIL, FAIL, FAIL;
- case D: PASS, EVALUATION_ERROR, PASS, FAIL, PASS.

Compute pass probability, majority agreement, adjacent pairs, and flip rate. Explain why case C is stable yet still wrong, and why case D must be read alongside coverage.

### Exercise C — Separating generator and judge variance

1. Generate 10 answer snapshots for the same question/context.
2. Score each snapshot 3 times with the same judge/rubric.
3. Build an answer × judge attempts matrix.
4. Compare between-answer variation against verdict variation on the same answer.
5. Sample disagreements for human review.

**Acceptance criteria:** identifies whether primary variance lies in the generator, judge, or both.

### Exercise D — A/B across 5 run blocks

1. Lock the dataset and evaluation policy.
2. Within each block, run both A and B in the same time window with randomized order.
3. Compute run-level pass rate/coverage and per-block deltas.
4. Compute mean delta, SD, and appropriate CI; warn if block count is small.
5. Analyze flipping cases and critical failures.

### Exercise E — Investigating drift

Create a simulated timeline showing pass rate dropping after a corpus update and a provider deployment update. Cross-check run manifests, retrieved IDs, model metadata, traces, and tokens/latency. Write a conclusion distinguishing **correlation** from proven causation.

### Self-check questions

1. Why is a single run insufficient to characterize quality?
2. Does temperature=0 guarantee a hosted LLM returns the same answer?
3. How does repeatability differ from reproducibility?
4. Why separate generation repeats from judge repeats?
5. What does 100% pass probability on a single run prove?
6. Why are N cases × R runs not N×R independent observations by default?
7. Which confounders do run blocks help mitigate?
8. Does flip rate count pairs where one run errored?
9. When does variation become a signal of drift?
10. Why can a rare critical failure still block a release?

**Hints:** (1) variation has not been estimated; (2) no; (3) repeating under the same conditions vs. another team's ability to recreate the workflow; (4) to separate the two sources; (5) only a single observation; (6) same case and run introduce dependence; (7) time/provider load and order; (8) no, only adjacent pairs with valid verdicts; (9) systematic trend linked to changes; (10) severe impact is not offset by averages.

## 25. Checklist before publishing a repeatability report

- [ ] Experiment plan records hypothesis, primary metric, run count, and stopping rule.
- [ ] Dataset, labels, prompt, judge/rubric, and corpus/index revisions are locked to the goal.
- [ ] Each execution has its own `run_id`; run blocks have order and timestamps.
- [ ] Attempts/retries never overwrite one another.
- [ ] Generator variance and judge variance are separated.
- [ ] Each run includes pass rate, coverage, error rates, and critical counts.
- [ ] Both run-level mean and pooled rate are reported with clear definitions.
- [ ] SD/IQR/range or intervals are reported to describe variation.
- [ ] Per-case pass probability, flip rate, and coverage are included.
- [ ] Stability is not conflated with accuracy; verified against ground truth/human review.
- [ ] A/B runs are interleaved/randomized within run blocks for paired comparisons.
- [ ] Bootstrap/CIs respect case/run-block structure.
- [ ] N×R verdicts are never treated as independent when cases are repeated.
- [ ] Drift is distinguished from random fluctuation with manifest diffs.
- [ ] Critical failures carry a hard veto per policy.
- [ ] Metrics/traces/latency/tokens/cost are recorded by role and run policy.
- [ ] `run_id`/`case_id`/PII/secrets are never placed in metric labels.
- [ ] Report preserves artifacts, snapshots, judge metadata, and limitations.
- [ ] Decision of PROMOTE/REJECT/INCONCLUSIVE/BLOCKED is backed by evidence.

## References

1. [Spring AI — Evaluation](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, and answer evaluation.
2. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient, ChatModel, VectorStore, tool observations, and tracing.
3. [Spring AI 2.1 — Metrics](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): operation metrics and token usage.
4. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer counters, timers, and histograms.
5. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/): descriptive statistics, variance, sampling, and confidence intervals.
6. [NIST — Measurement Process Characterization](https://www.itl.nist.gov/div898/handbook/mpc/mpc.htm): evaluating variability and measurement systems.
7. [SciPy — Bootstrap](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html): principles of bootstrap confidence intervals.
8. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): latency percentiles and histogram buckets.
9. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in logs and telemetry.

> **Takeaway:** An evaluation result is never a single fixed number. Execute repeats under documented conditions, retain every attempt, measure variance per run and per case, separate generator from judge, and distinguish **random fluctuation** from **systematic drift**. Only when coverage, stability, critical failures, latency, and cost all satisfy policy does the team have sufficient evidence for a release decision.
