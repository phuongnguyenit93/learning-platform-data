# Sample Size, Uncertainty Intervals, and Limits of Conclusions

> **Chapter:** Experiment Comparison
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality with datasets, relevance, fact checking, and RAG/tool calling tests; combine metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.
>
> **Technical context:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Numbers in this lesson are synthetic examples for learning methodology, not benchmarks of a specific model/provider.

## 1. Why does sample size govern the reliability of conclusions?

An evaluation run reports candidate B achieved **92% PASS** vs. baseline A at **90%**. At first glance, B looks 2 percentage points better. Yet if each arm has only 25 cases, that gap could simply be sample noise. With 2,500 representative cases and tightly controlled measurement, the exact same difference can provide far stronger evidence.

An evaluation report must answer:

- **Which set are we inferring about?** Only the current regression suite, or all questions users might ask?
- **How many independent observation units exist?** How many distinct cases, documents/topics, and run blocks?
- **How uncertain are the results?** What are the confidence intervals, run-to-run variation, and coverage?
- **Is the difference practically meaningful?** Is 2 percentage points large enough to change a business decision?
- **Which biases do confidence intervals fail to capture?** Unrepresentative datasets, judge bias, label errors, corpus drift, or missing verdicts?

**A large sample size does not automatically make a measurement valid.** One million duplicate questions, one single document, or one shared bug can produce massive rows of data yet very little independent information.

### Learning outcomes

After this lesson, you can:

1. Define the population, sampling frame, and observation unit before choosing sample size.
2. Distinguish cases, attempts, run blocks, and valid verdicts.
3. Estimate sample size for a PASS rate at a target precision.
4. Read Wilson intervals and understand confidence interval limits when samples are small or zero critical events occur.
5. Plan A/B sample sizes for independent proportions and paired comparisons.
6. Adjust inference when cases cluster by document, domain, or user.
7. Separate sampling uncertainty, generator variance, judge variance, and operational missingness.
8. Choose bootstrap/paired analyses suited to RAG and tool calling data.
9. Control multiple comparisons, optional stopping, and post-hoc result selection.
10. Write reports that state the scope of conclusions and what the data does not prove.

## 2. Defining the population before computing sample size

The **population** is the set of scenarios to which conclusions apply. The **sampling frame** is the practical source from which samples can be drawn. The **evaluation sample** is the selected and executed set of cases.

Example for a policy RAG assistant:

| Concept | Example |
|---|---|
| Population | Vietnamese questions on internal policies the assistant will receive after deployment |
| Sampling frame | Topic groups, document types, synthetic questions, and authorized traffic samples |
| Unit of analysis | One case ID representing one Q&A scenario with ground truth |
| Cluster | A policy document, topic, workflow, or shared source group |
| Evaluation sample | 300 cases selected under the sampling plan |
| Metric | Fact-check pass rate, relevance, critical case rate, retrieval recall@k |

If the goal is solely checking **the exact 120 fixed cases in the regression suite**, run all 120 and report descriptive results on that suite. Do not pretend those 120 cases are a random sample of all user questions.

If you want conclusions about **future scenarios**, explain how the 120 cases were selected, whether they represent domains, difficulties, and traffic, and which areas remain uncovered.

### Units that must not be conflated

| Unit | Meaning | Can substitute for case count? |
|---|---|---|
| Unique case ID | One evaluation scenario | Primary unit when generalizing across scenarios |
| Attempt | One execution of a case, possibly a retry | No; retries do not create new cases |
| Run | One execution of an arm over the dataset | No; runs measure variation |
| Run block | A block pairing A and B close together in time | No; controls time/provider effects |
| Assessment | One judge pass scoring one answer snapshot | No; multiple assessments on the same answer measure judge variance |
| Incident | One recorded failure | No; one case can contain multiple incidents |
| Document/topic cluster | Group of cases sharing a source or context | Crucial because within-cluster cases may correlate |

**100 cases × 5 runs does not automatically become 500 independent cases.** You may have 500 verdicts, yet only 100 distinct scenarios.

## 3. Four sources of uncertainty in evaluation

Separate at least four sources:

1. **Sampling uncertainty:** selecting a different set of cases from the same population can shift results.
2. **Generator/run variation:** given the same case/context, a hosted model can emit different answers across calls.
3. **Judge/measurement variation:** given the same answer/evidence, an evaluator can flip scores or verdicts.
4. **Operational missingness:** timeouts, 429s, tool failures, skipped cases, or missing traces/usage drop part of the measurement.

| Source | How to inspect |
|---|---|
| Sampling | Draw more independent cases, stratified properly for the population |
| Generator | Repeat generation on identical inputs and store every attempt |
| Judge | Re-score identical answer/evidence snapshots multiple times or cross-check human labels |
| Operational | Execute multiple run blocks, track error rates/coverage and provider metadata |

A pass-rate confidence interval captures only part of the uncertainty under statistical assumptions. It **does not automatically capture** judge bias, dataset selection bias, or model alias drift.

## 4. How to sample so results are meaningful

### Simple random sample

Every case in the sampling frame has an equal probability of selection. This is straightforward to interpret if the frame is complete and cases genuinely share equal selection eligibility.

### Stratified sample

Partition beforehand by business group/difficulty/risk and sample within each stratum:

| Slice | Population/traffic share | Evaluation sample |
|---|---:|---:|
| Policy / Easy | 40% | 60 |
| Policy / Hard | 10% | 60 |
| Orders / Medium | 25% | 60 |
| Tech support / Hard | 5% | 60 |
| Other groups | 20% | 60 |

This example **oversamples hard and risky groups** to ensure enough cases for analysis. To compute a traffic-representative score, apply pre-registered weights matching selection probabilities/traffic shares; never report the raw micro average of a balanced sample as traffic accuracy.

### Cluster sampling

Select documents/topics first, then draw multiple questions from each document. This is convenient when building RAG benchmarks, yet questions from the same document can be correlated. Account for cluster effects when estimating uncertainty.

### Convenience sample

Use readily available easy questions, developer-invented questions, or cases the model is known to pass. Useful for smoke tests, yet insufficient for general quality claims.

**No sample size can cure sampling bias.** Adding 10,000 questions from the same easy category still misses hard, high-risk workflows.

## 5. Sample size for a single PASS rate: precision target

To estimate a proportion \(p\) within margin of error \(E\) at a chosen confidence level, an approximate planning formula for a simple random sample is:

\[
n_0=\frac{z_{1-\alpha/2}^{\,2}\,p(1-p)}{E^2}.
\]

Where:

- \(p\): expected rate from a pilot or prior data;
- \(E\): desired half-width, e.g., 0.03 for ±3 percentage points;
- \(z_{1-\alpha/2}\): standard normal quantile, roughly 1.96 for 95% confidence;
- \(n_0\): planned sample size before rounding up.

If \(p\) is unknown, choose \(p=0.5\) for conservative planning because \(p(1-p)\) peaks at 0.5.

### Planning examples

At 95% confidence, \(z=1.96\):

| Planning rate | Target margin | Approximate n | Rounded sample size |
|---:|---:|---:|---:|
| 90% | ±5 pp | 138.3 | **139** |
| 90% | ±3 pp | 384.2 | **385** |
| 50% (unknown p) | ±3 pp | 1,067.1 | **1,068** |
| 50% (unknown p) | ±5 pp | 384.2 | **385** |

For instance, if a pilot shows a fact-check pass rate around 90% and the team wants roughly ±3 pp precision, you need around 385 **independent eligible cases** under simple random sampling assumptions. With clustering, nonresponse/missingness, or stratification, adjust the design accordingly.

### Finite population correction

If the goal is strictly estimating a proportion over a finite population of \(N\) items sampled randomly **without replacement**, you may apply the finite population correction:

\[
n_{\mathrm{FPC}}=
\frac{n_0}{1+\frac{n_0-1}{N}}.
\]

For example, with \(n_0=385\) and a total population of \(N=500\), the adjusted sample size is roughly 218. Apply this correction only when the sampling design genuinely samples without replacement from the finite population of interest. If generalizing to future questions outside the current frame, never apply FPC merely because the benchmark dataset has finite size.

### This is sample size for precision, not A/B power

The formula above answers: **how many samples are needed to estimate one proportion within a desired error margin?**

It does not answer: **how many samples are needed to detect a 2-percentage-point gain of candidate over baseline?** The second question requires effect size, alpha, power, and a paired/unpaired design.

## 6. Wilson interval for binomial proportions

With \(x\) PASSes out of \(n\) valid verdicts:

\[
\hat p=\frac{x}{n}.
\]

The Wilson score interval is generally more reliable than the Wald interval \(\hat p \pm z\sqrt{\hat p(1-\hat p)/n}\), especially when proportions approach 0/1 or sample sizes are small.

Let:

\[
d=1+\frac{z^2}{n},
\qquad
c=\frac{\hat p+\frac{z^2}{2n}}{d},
\]

\[
h=\frac{z}{d}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}.
\]

Wilson interval:

\[
[\max(0,c-h),\ \min(1,c+h)].
\]

### Example: same 90%, different sample sizes

| Result | PASS rate | Wilson 95% CI (approx.) |
|---|---:|---:|
| 9/10 | 90% | 59.6%–98.2% |
| 90/100 | 90% | 82.6%–94.5% |
| 900/1,000 | 90% | 87.98%–91.71% |

Same 90% point estimate, yet uncertainty shrinks as independent observations grow. **Never present only the point estimate without the interval and N.**

### Interpreting a 95% confidence interval

Under the frequentist interpretation, if you repeat the sampling and interval-construction procedure many times under the same assumptions, roughly 95% of constructed intervals will contain the fixed parameter.

Avoid mechanically stating "there is a 95% probability the parameter lies inside this interval" after an interval is computed. That phrasing belongs to a Bayesian framework with its own prior/model, not the frequentist definition.

## 7. Zero critical failures in a sample does not prove zero risk

This limitation is especially crucial for AI applications that issue business advice, invoke tools, or access data.

If you observe **0 critical events across n independent cases**, an approximate one-sided 95% upper bound for the event probability is:

\[
p_{\mathrm{upper}}=1-0.05^{1/n}\approx\frac{3}{n}.
\]

This approximation is commonly called the *rule of three*.

| Independent cases, zero criticals seen | Approx. 95% upper bound |
|---:|---:|
| 30 | 10% |
| 100 | 3% |
| 500 | 0.6% |
| 1,000 | 0.3% |
| 3,000 | 0.1% |

Hence, **0 criticals on 100 cases does not prove critical risk is 0**. It only shows no event was observed in that sample; under a simple model the upper bound can still be several percent.

To target an upper bound below 0.1% with zero observed events requires roughly 3,000 independent cases under the rule of three. With rare events, clustering, or sampling bias, larger/different designs are required and assumptions must be evaluated.

**Critical failures can also span multiple failure classes.** If a benchmark omits prompt injection, unauthorized tool use, or sensitive data scenarios, zero criticals in that benchmark does not prove safety against untested threats.

## 8. Sample size for A/B with two independent proportions

If A and B are evaluated on two **separate, independent** groups of cases, an approximate planning formula with equal allocation is:

\[
n_{\mathrm{per\ arm}}\approx
\frac{2(z_{1-\alpha/2}+z_{1-\beta})^2\bar p(1-\bar p)}
{\delta^2}.
\]

Where:

- \(\delta\): minimum difference to detect;
- \(\bar p\): expected average proportion across the two arms;
- \(\alpha\): type-I error rate;
- \(1-\beta\): statistical power.

### Example

Suppose:

- baseline is around 90%;
- candidate needs to detect an increase to 93% (3 pp delta);
- two-sided alpha 5%;
- power 80%;
- equal A/B allocation.

With \(z_{0.975}\approx1.96\), \(z_{0.8}\approx0.84\), \(\bar p\approx0.915\), the approximate formula yields roughly **1,356 cases per arm**.

This is a simple planning estimate. More exact formulas use \(p_A,p_B\), continuity corrections, or dedicated methods. If A and B run on the same case IDs, design a paired comparison rather than using this independent-sample formula.

### Minimum detectable effect (MDE)

Do not pick an MDE merely because it is "easy to reach statistical significance." It should reflect an improvement worthwhile enough to justify changing the prompt/model/pipeline after weighing:

- current failure impact;
- inference/judge cost;
- latency and user experience;
- regression risk on critical slices;
- operational effort and rollback cost.

A +0.2 pp change can yield a tiny p-value with millions of cases yet lack practical value. Conversely, a 5 pp gain on a critical safety slice can be very worthwhile even if the benchmark is small and CIs remain wide; in that case, state the uncertainty clearly.

## 9. Sample size for paired A/B

In evaluation, A and B usually run on **the same case IDs**. Results are therefore correlated, and you should not apply the two-independent-sample formula as if the groups were wholly separate.

For each case, there are two discordant pair types:

- \(b\): A PASS, B FAIL (*regression*);
- \(c\): A FAIL, B PASS (*improvement*).

In the **planning formula**, \(b\) and \(c\) are proportions/probabilities of the two discordant pair types across all paired cases, not raw counts. When reporting the four-cell table post-run with \(B\) valid pairs, use \(\hat b=N_{A\text{-only}}/B\) and \(\hat c=N_{B\text{-only}}/B\).

Then \(q=b+c\) is the discordant-pair rate and \(\delta=c-b\) is the paired pass-rate difference in proportion units.

An approximate planning formula for the number of **paired cases**:

\[
n\approx
\frac{(z_{1-\alpha/2}+z_{1-\beta})^2(q-\delta^2)}
{\delta^2}.
\]

Here \(q\) must be estimated from a pilot or chosen conservatively. When discordant counts are small, use exact McNemar power or simulation instead of the normal approximation.

### Paired planning example

Suppose a pilot shows roughly 10% of pairs disagree (\(q=0.10\)), and we want to detect a 3 pp paired delta (\(\delta=0.03\)) at 5% alpha and 80% power:

\[
n\approx
\frac{(1.96+0.84)^2(0.10-0.03^2)}{0.03^2}
\approx864\ \text{paired cases}.
\]

This figure is an **approximate estimate** depending on q. Lower discordance reduces required pairs; higher discordance or a smaller effect increases sample size.

### Post-run: four-cell table and McNemar

| | B PASS | B FAIL |
|---|---:|---:|
| A PASS | Both pass | A-only pass = b |
| A FAIL | B-only pass = c | Both fail |

McNemar tests the balance between \(b\) and \(c\), rather than comparing two independent rates. When \(b+c\) is small, use the exact test. Confidence intervals for the paired delta should come from paired data (e.g., paired bootstrap or an appropriate method), not by subtracting two independent Wilson intervals.

## 10. Clustering: multiple questions from the same document are not independent

In RAG, 50 questions might rely on one policy document. If that document has an error or the index drops a chunk, all 50 questions can fail together. Counting them as 50 independent observations makes confidence intervals artificially narrow.

A simple formula estimates the design effect for clusters of average size \(m\) and intraclass correlation \(\rho\):

\[
DEFF=1+(m-1)\rho.
\]

Approximate effective sample size:

\[
n_{\mathrm{eff}}\approx\frac{n}{DEFF}.
\]

### Example

With 100 questions, 10 questions per document (\(m=10\)), and within-cluster correlation \(\rho=0.5\):

\[
DEFF=1+9(0.5)=5.5.
\]

\[
n_{\mathrm{eff}}\approx100/5.5\approx18.2.
\]

The 100 verdict rows correspond to roughly 18 independent observations under this approximation. This illustrates that **adding more questions from the same source does not substitute for adding more independent sources**.

### Ways to reduce cluster bias

- Sample more independent documents/topics.
- Cap cases per document when the goal is generalizing across documents.
- Store `cluster_id` in the dataset/report (do not put it in metric labels if cardinality is high).
- Use cluster bootstrap or random-effects models when inference is required.
- If the goal is testing a single fixed corpus, state explicitly that conclusions apply only to that corpus snapshot.

The design effect formula above assumes roughly equal cluster sizes. When cluster sizes vary widely, ICC is complex, or multiple levels exist (document → topic → user), use an appropriate method rather than treating the simple formula as an exact correction.

## 11. Repeating runs does not substitute for adding cases

Suppose you have:

- 20 distinct cases;
- each case run 10 times;
- 200 verdicts total.

Ten repeats estimate the **stochastic variation of those 20 cases** more accurately, but do not turn the benchmark into 200 cases representing the population. Population uncertainty still rests primarily on the 20 scenarios.

### Two different questions

| Goal | What to increase |
|---|---|
| Does the model answer steadily for the same scenario? | Generation repeats per case |
| Is the judge consistent on the same answer? | Judge repeats per answer snapshot |
| Does quality generalize to new questions? | Independent cases and sampling frame diversity |
| Does the provider vary over time? | Run blocks spanning time windows |
| Does A/B improve steadily across runs? | Paired run blocks and paired cases |

### Hierarchical structure

~~~text
Population of cases
  └── Sampled case IDs
        ├── Run block 1
        │     ├── Generator attempt
        │     └── Judge assessment
        ├── Run block 2
        │     ├── Generator attempt
        │     └── Judge assessment
        └── ...
~~~

During analysis, preserve links across `case_id`, `run_block_id`, `run_id`, `attempt_id`, and `assessment_id`. Never flatten everything into one verdict list and run a simple binomial formula while ignoring dependencies.

## 12. Confidence intervals for scores and non-binary metrics

Pass/fail is binary; 0–4 scores, continuous relevance scores, or latencies are different data types.

### Ordinal 0–4 scores

- Report counts at every score level.
- Report median and IQR.
- You may bootstrap median/mean if the resampling unit is chosen properly.
- Do not interpret ordinal scores as absolute intervals unless the rubric guarantees interval spacing.
- When the rubric changes, re-score the same snapshots under a common rubric or issue a new revision.

### Latency

- Report distribution, p50/p90/p95, sample count, and timeout rate.
- Because latency is typically right-skewed, mean can be pulled by the tail.
- Percentile bootstraps require enough observations and must resample by case/run block as appropriate.
- Histogram buckets must have sufficient resolution around SLO thresholds.

### Cost

- Report mean/median cost per eligible case and per completed case if both are helpful.
- Missing usage must remain an explicit status; never default cost to 0.
- Separate generator, judge, embedding, and tool costs.
- If the rate card changes, report actual spend and normalized cost under a single price revision.

Never use one CI method for every metric type. Choose according to sampling design, distribution, pairing, and research question.

## 13. Bootstrapping the right sampling unit

Bootstrapping resamples observed data to estimate a statistic's distribution. In evaluation, what matters most is **resampling the right unit**.

| Question | Suggested resampling unit |
|---|---|
| Pass rate over independent cases | Case IDs |
| Paired A/B delta | Case ID, keeping A/B pairs together |
| Many questions from the same document | Document/topic clusters |
| Variation across time blocks | Run blocks |
| Generator + judge repeats | Preserve case → generation → assessment hierarchy |

### Paired bootstrap

1. Resample case IDs with replacement.
2. For each selected case, keep its A and B verdicts together.
3. Recompute the paired delta.
4. Repeat for the pre-registered number of bootstrap replicates.
5. Use an appropriate percentile/BCa interval and record seed, replicates, and resampling unit.

Never bootstrap A and B independently under a paired design; doing so breaks the correlation structure.

### Cluster bootstrap

When questions from the same document/topic correlate, resample **clusters** first and retain all cases within each sampled cluster. Resampling individual cases independently can produce overly narrow intervals.

### Bootstrapping cannot cure bias

If the sampling frame omits an important group of questions, bootstrapping from that frame will not synthesize the missing group. Bootstrapping reflects variation within observed data under the resampling design; it never fixes dataset selection bias, judge bias, or ground-truth errors.
## 14. Power, alpha, beta, and MDE

When testing an A/B hypothesis:

- **Alpha (\(\alpha\))**: design type-I error probability — concluding a difference exists when the null hypothesis is true.
- **Beta (\(\beta\))**: type-II error probability at the assumed effect size.
- **Power = \(1-\beta\)**: probability of detecting the specified effect size if it truly exists under the assumptions.
- **MDE**: smallest effect size the design aims to detect.

For example, alpha 5%, power 80%, MDE 3 pp. This does not guarantee every 3 pp difference will be caught; 80% power is a conditional probability under the model and assumptions.

### Statistical significance is not practical significance

| Outcome | Interpretation |
|---|---|
| Delta +0.2 pp, narrow CI, tiny p | Potentially statistically significant, yet too small to justify product changes |
| Delta +5 pp, wide CI | Potentially large effect, yet evidence remains uncertain |
| Delta +1 pp, critical cases rise | Never ignore critical regressions for an average gain |
| Delta near 0, CI lies within pre-registered equivalence margin | May support non-inferiority/equivalence conclusions under a proper design |

Never use "p > 0.05" to claim A and B are equivalent. To conclude equivalence or non-inferiority, define a margin upfront and use the corresponding test/CI.

## 15. Multiple comparisons: more slices mean more chance findings

A report might examine:

- 3 business groups;
- 3 difficulty levels;
- 4 scenarios;
- 5 metrics;
- multiple model/prompt versions.

Testing dozens or hundreds of hypotheses and picking only slices with pretty p-values inflates false positives.

### How to manage it

1. Pre-select the **primary metric** and a few **critical slices**.
2. Distinguish confirmatory analysis from exploratory analysis.
3. For multiple confirmatory tests, consider Holm/Bonferroni to control family-wise error or Benjamini–Hochberg when controlling the false discovery rate.
4. Publish all inspected slices, not only favorable ones.
5. Never switch the primary metric after viewing results.

Multiple-comparison adjustments can reduce power; account for this trade-off during sample-size planning.

## 16. Optional stopping and peeking at results

A common mistake:

1. Run 50 cases, see B winning.
2. Run 50 more cases, see the delta shrink.
3. Keep running until p-value drops below 0.05.
4. Stop and publish results as if tested only once.

Continuously peeking and stopping once a threshold is crossed inflates type-I error unless an appropriate sequential design is used.

### Stopping rules

- Pre-register sample size/run blocks.
- Define stopping conditions for quotas, safety incidents, or system failures.
- If interim analyses are desired, use an appropriate group-sequential design, alpha-spending function, or confidence sequence.
- Never delete already-executed runs when changing plans.
- Document every deviation and isolate exploratory analysis.

**Not all repeated monitoring is wrong.** Production monitoring requires continuous alerting; the key is distinguishing operational alerting from a hypothesis test with alpha/stopping rules.

## 17. Judges and ground truth impose further measurement limits

A narrow confidence interval does not mean answers are right if:

- expected claims are wrong;
- dataset labels contain errors;
- the judge favors longer answers;
- the judge has self-preference or position bias;
- context contains prompt injection;
- the rubric omits business exceptions;
- the same judge both generated ground truth and evaluated answers.

### Calibration

1. Build a human-labeled calibration set covering right/wrong answers, paraphrases, missing evidence, distractors, and safety cases.
2. Compare judge vs. human labels: agreement, false pass, false fail, and critical false negatives.
3. Lock judge model/prompt/rubric revisions within an A/B comparison.
4. If changing the judge, re-score both arms' answer/evidence snapshots with the new judge.
5. Have humans review critical failures and high-risk disagreements.

### Verdict misclassification

Suppose a judge has imperfect sensitivity/specificity. Measured pass rate then reflects **system + measurement**, not solely the generator. Adding cases shrinks sampling error but never removes systematic judge bias.

For rare critical events, judge false negatives are especially dangerous. Perform targeted human audits on risky cases rather than relying solely on random sampling.

## 18. Missingness, coverage, and practical sample size

To obtain \(n\) valid verdicts given an expected coverage rate \(c\), preliminary assigned cases should be roughly:

\[
N_{\mathrm{assigned}}\approx\frac{n}{c}.
\]

For example, needing 385 valid verdicts at 95% expected coverage:

\[
N_{\mathrm{assigned}}\approx385/0.95\approx406.
\]

This is only a simple buffer adjustment. If missingness depends on difficulty or case type, increasing sample size does not fix the resulting bias.

### Distinguishing missingness

| Status | Handling |
|---|---|
| Generation error | Record execution error; do not count as a quality FAIL if no answer exists |
| Evaluation error | Record judge error; exclude from pass denominator |
| Tool error | Record operational tool error; score answer only if rubric has sufficient evidence |
| Skipped | Report skipped and reason |
| Missing row | Lowers coverage; locate dropped case/run |
| Not applicable | Exclude from metric eligibility per policy |

Never reuse one metric's denominator for another metric. Fact checking, retrieval recall, tool correctness, and abstention can have different eligible sets.

### Missingness can induce selection bias

If candidate B times out mainly on hard cases, its pass rate on remaining evaluated cases can look deceptively strong. Report coverage by arm, slice, and cause; a measurement gate can block conclusions when coverage falls short.

## 19. Which conclusions are permitted?

A report should separate three layers:

### Descriptive — describing the executed data

Example:

> Across 400 evaluated cases in regression suite revision v5, B achieved 360 PASS out of 380 valid verdicts, a 94.7% pass rate with 95% coverage.

This describes observed numbers without generalizing to all users.

### Inferential — inferring within stated assumptions

Example:

> Under the selected sampling plan and Wilson interval, the pass rate on the population represented by the sampling frame is estimated within ...

State the sampling frame, independence/clustering assumptions, judge calibration, and uncertainty intervals explicitly.

### Causal — concluding that changing X caused Y

To conclude a new prompt **caused** an improvement, control other variables, use proper A/B allocation and run blocks/interleaving, and avoid concurrent model/index/judge changes. If prompt, model, retriever, and corpus all changed together, conclude only that the new bundle behaved differently—do not attribute it to the prompt alone.

### Limitations that must be disclosed

- Which languages, domains, difficulties, or user intents does the dataset omit?
- How many independent cases/clusters exist?
- How many attempts/runs ran and how were retries handled?
- Did coverage/error rates differ between A and B?
- Does the judge have human calibration?
- Is the provider's resolved model revision known?
- Were critical failures reviewed?
- Was there multiple comparisons or optional stopping?
- Which uncertainties do CIs capture, and which do they omit?

## 20. Java 21: computing Wilson intervals and planning sample sizes

The pure-JDK code below provides:

- Wilson confidence interval for a proportion;
- approximate sample size for target precision;
- one-sided upper bound when zero events are observed.

### File `ProportionPlanning.java`

~~~java
package com.example.aiquality.statistics;

public final class ProportionPlanning {
    private ProportionPlanning() {}

    public record Interval(double lower, double upper) {}

    public static Interval wilson(
            int successes, int trials, double z) {
        if (trials <= 0 || successes < 0 || successes > trials
                || !Double.isFinite(z) || z <= 0) {
            throw new IllegalArgumentException("Invalid Wilson parameters");
        }

        double n = trials;
        double p = successes / n;
        double z2 = z * z;
        double denominator = 1.0 + z2 / n;
        double center = (p + z2 / (2.0 * n)) / denominator;
        double halfWidth = z / denominator
                * Math.sqrt(p * (1.0 - p) / n
                    + z2 / (4.0 * n * n));

        return new Interval(
                Math.max(0.0, center - halfWidth),
                Math.min(1.0, center + halfWidth));
    }

    public static long requiredSampleSize(
            double expectedRate,
            double marginOfError,
            double z) {
        if (!Double.isFinite(expectedRate) || expectedRate <= 0
                || expectedRate >= 1
                || !Double.isFinite(marginOfError)
                || marginOfError <= 0 || marginOfError >= 1
                || !Double.isFinite(z) || z <= 0) {
            throw new IllegalArgumentException("Invalid planning parameters");
        }

        double estimate = z * z * expectedRate
                * (1.0 - expectedRate)
                / (marginOfError * marginOfError);
        if (estimate > Long.MAX_VALUE) {
            throw new IllegalArgumentException("Sample size exceeds limit");
        }
        return (long) Math.ceil(estimate);
    }

    public static double zeroEventUpperBound(
            int trials, double alpha) {
        if (trials <= 0 || !Double.isFinite(alpha)
                || alpha <= 0 || alpha >= 1) {
            throw new IllegalArgumentException("Invalid zero-event parameters");
        }
        return 1.0 - Math.pow(alpha, 1.0 / trials);
    }
}
~~~

### How to call it

~~~java
double z95 = 1.959963984540054;

var interval = ProportionPlanning.wilson(90, 100, z95);
long n = ProportionPlanning.requiredSampleSize(0.90, 0.03, z95);
double criticalUpper = ProportionPlanning.zeroEventUpperBound(100, 0.05);

System.out.printf("Wilson: %.3f - %.3f%n",
        interval.lower(), interval.upper());
System.out.printf("Required n: %d%n", n);
System.out.printf("Zero-event upper bound: %.3f%n", criticalUpper);
~~~

`zeroEventUpperBound` computes the exact one-sided binomial upper bound when zero events are observed under an independent Bernoulli model; the rule of three is an approximation. It does not account for clustering or event-detection bias.

## 21. JUnit 5 for calculations and boundary checks

### File `ProportionPlanningTest.java`

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import com.example.aiquality.statistics.ProportionPlanning;

class ProportionPlanningTest {

    private static final double Z_95 = 1.959963984540054;

    @Test
    void wilsonIntervalContainsObservedRate() {
        var ci = ProportionPlanning.wilson(90, 100, Z_95);

        assertTrue(ci.lower() < 0.90);
        assertTrue(ci.upper() > 0.90);
        assertTrue(ci.lower() >= 0.0);
        assertTrue(ci.upper() <= 1.0);
        assertTrue(ci.lower() < ci.upper());
    }

    @Test
    void largerSampleProducesNarrowerWilsonInterval() {
        var small = ProportionPlanning.wilson(9, 10, Z_95);
        var large = ProportionPlanning.wilson(900, 1000, Z_95);

        double smallWidth = small.upper() - small.lower();
        double largeWidth = large.upper() - large.lower();
        assertTrue(largeWidth < smallWidth);
    }

    @Test
    void calculatesPlanningSampleSize() {
        assertEquals(385,
            ProportionPlanning.requiredSampleSize(0.90, 0.03, Z_95));
        assertEquals(1068,
            ProportionPlanning.requiredSampleSize(0.50, 0.03, Z_95));
    }

    @Test
    void zeroEventUpperBoundShrinksAsSampleGrows() {
        double hundred = ProportionPlanning.zeroEventUpperBound(100, 0.05);
        double thousand = ProportionPlanning.zeroEventUpperBound(1000, 0.05);

        assertTrue(hundred > 0.02 && hundred < 0.04);
        assertTrue(thousand < hundred);
    }

    @Test
    void rejectsInvalidInputs() {
        assertThrows(IllegalArgumentException.class,
            () -> ProportionPlanning.wilson(11, 10, Z_95));
        assertThrows(IllegalArgumentException.class,
            () -> ProportionPlanning.requiredSampleSize(0.9, 0.0, Z_95));
        assertThrows(IllegalArgumentException.class,
            () -> ProportionPlanning.zeroEventUpperBound(0, 0.05));
    }
}
~~~

This is **instructional code**, not built or run within the scope of writing this lesson. It does not replace vetted statistical libraries for exact tests, paired CIs, power analysis, or complex survey designs. For critical release reports, verify results against an independent statistical implementation and review assumptions.

## 22. Sample-size planning workflow for an experiment

~~~mermaid
flowchart TD
  A["Define population and decision to support"] --> B["Choose metric, eligibility, and observation unit"]
  B --> C["Design sampling frame and strata/clusters"]
  C --> D["Pilot: estimate p, variance, discordance, coverage"]
  D --> E["Choose precision or MDE/power"]
  E --> F["Compute n and adjust for design effect/missingness"]
  F --> G["Pre-register run count, stopping rule, primary slices"]
  G --> H["Run A/B or repeated runs, save all attempts"]
  H --> I["Check coverage, judge calibration, manifests"]
  I --> J["CI/paired analysis/cluster bootstrap"]
  J --> K["Assess critical failures and limits of conclusions"]
  K --> L["PROMOTE / REJECT / INCONCLUSIVE"]
~~~

### Sample plan

~~~yaml
experiment_id: "rag-sample-size-001"
question: "Does Prompt B improve fact-check pass rate?"
population: "Vietnamese questions in scoped policy domains"
sampling_frame_revision: "policy-frame-v3"
sampling_design:
  type: "stratified_by_business_and_difficulty"
  cluster_unit: "source_document"
primary_metric:
  id: "fact_check_pass_rate"
  eligibility_revision: "fact-check-eligible-v2"
  minimum_effect_pp: 3.0
  alpha_two_sided: 0.05
  power: 0.80
comparison:
  design: "paired_case_ids"
  planning_discordance_rate: 0.10
  estimated_paired_cases: 864
  run_blocks: 5
guardrails:
  minimum_paired_coverage: 0.98
  maximum_critical_cases: 0
  maximum_generation_error_rate: 0.02
  maximum_evaluation_error_rate: 0.01
stopping:
  type: "fixed_sample"
  no_unplanned_peeking: true
judge:
  model_revision: "judge-model-revision"
  rubric_revision: "fact-check-v2"
  human_calibration_revision: "human-labels-v3"
~~~

This is an example project-defined schema. `estimated_paired_cases` must be calculated from real pilot data/assumptions; 864 simply matches the \(q=0.10\), 3 pp delta, 5% alpha, 80% power example in Section 9.

## 23. Reporting: presenting results and limitations together

A report can follow this structure:

| Component | Required content |
|---|---|
| Research question | Question and decision to support |
| Target population | Domain, language, workflow, and time scope |
| Sampling design | Frame, strata, clusters, weights, and exclusions |
| Sample size | Planned N, observed N, unique cases, run blocks, attempts |
| Metric definitions | Eligibility, denominator, scoring policy, threshold |
| Estimates | Pass rate, score distribution, critical case count |
| Uncertainty | CI, paired delta interval, run variation, cluster method |
| Coverage | Missing, generation/evaluation/tool errors by slice |
| Calibration | Judge/human agreement, false pass/false fail |
| Operations | Latency, tokens, cost, provider/model metadata |
| Limitations | Selection bias, small slices, unknown model revision, drift |
| Decision | PROMOTE/REJECT/INCONCLUSIVE and rationale |

### Example of writing a properly bounded conclusion

> Across 400 cases sampled with stratification from sampling frame policy-v3, candidate B achieved a 93% fact-check pass rate on 392 valid verdicts; paired coverage was 98%. The estimated paired delta is +2.1 percentage points, though the interval still spans very small improvements. Zero critical failures were observed in the sample; this does not prove critical risk is zero. Conclusions apply only to the policy domains and corpus revision included in the sampling frame. Expand the hard-case sample before broad rollout.

This is **simulated example phrasing**, not real results. This style separates estimates, uncertainty, coverage, and generalization scope.

## 24. Limitations that larger sample sizes cannot solve

| Limitation | Why adding cases is insufficient | What to do |
|---|---|---|
| Sampling bias | Unrepresentative sample | Improve frame and stratification |
| Ground-truth errors | Systematic label mistakes | Domain review and versioned labels |
| Judge bias | Evaluator errs in a consistent direction | Human calibration, blind review |
| Model alias drift | Unlogged backend changes | Resolved revision/metadata if supported by provider |
| Corpus/index drift | Input evidence shifts | Snapshots and manifests |
| Unrealistic tool fixtures | Benchmark misses real side effects | Sandbox fixtures with realistic coverage |
| Prompt injection absent from dataset | Cannot measure untested threats | Threat-model-driven test cases |
| Cluster dependence | Effective N is below raw N | Cluster-aware analysis |
| Missing not at random | Hard cases drop verdicts disproportionately | Coverage analysis and sensitivity analysis |
| Multiple testing | Inflates false discoveries | Pre-registration and correction |
| Optional stopping | Distorts alpha via peeking | Appropriate fixed/sequential design |
| External validity | Results do not automatically transfer to new domains | Validate on the new target population |

A very narrow confidence interval can still **precisely measure an unrepresentative benchmark**. Statistical precision and validity are two distinct concerns.

## 25. Checklist before publishing conclusions

- [ ] Target population and decision to support are explicitly stated.
- [ ] Sampling frame, exclusions, and case selection method are versioned.
- [ ] Observation units distinguish cases, clusters, runs, attempts, and assessments.
- [ ] Sample size is planned for precision or MDE/power before running.
- [ ] When expected rate is unknown, conservative planning assumptions are explained.
- [ ] For paired A/B, a paired design is used accounting for the discordant-pair rate.
- [ ] Clustering/stratification adjustments are applied when cases are dependent.
- [ ] Independent case count is not confused with N×R repeated verdicts.
- [ ] Point estimate, N, CI, and calculation method are reported.
- [ ] Critical zero-event results are interpreted via upper bounds rather than claiming zero risk.
- [ ] Generator variance and judge variance are measured separately when needed.
- [ ] Coverage/errors/missingness are reported by arm and slice.
- [ ] Judge calibration, label quality, and evidence snapshots are verified.
- [ ] Multiple comparisons and stopping rules are pre-registered.
- [ ] Statistical significance is distinguished from practical significance.
- [ ] Causal conclusions are stated only when the design controls confounders.
- [ ] Report specifies generalization scope and untested domains.
- [ ] Critical failures have human review and an appropriate veto policy.
- [ ] Latency/tokens/cost are computed with explicit metric scope and rate card.

## References

1. [NIST Engineering Statistics Handbook — Proportions](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm): proportion estimation and confidence intervals.
2. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/): sample design, precision, hypothesis testing, and experimental design.
3. [Cochran, Sampling Techniques](https://www.wiley.com/en-us/Sampling+Techniques%2C+3rd+Edition-p-9780471162407): stratified/cluster sampling and sample-size planning.
4. [SciPy — Proportion Confidence Intervals](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats._result_classes.BinomTestResult.proportion_ci.html): interval methods for binomial proportions.
5. [SciPy — Bootstrap](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html): bootstrap confidence intervals.
6. [Spring AI — Evaluation](https://docs.spring.io/spring-ai/reference/api/testing.html): evaluators and evaluation requests in AI testing.
7. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations, traces, and token usage.
8. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics, timers, and histograms.
9. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentiles and histogram buckets.
10. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in logs and telemetry.

> **Takeaway:** Sample size is not a decorative number in a report. It must start from the population, observation unit, metric, target precision or effect size, and data dependence structure. Report uncertainty intervals, coverage, judge calibration, and sampling limits together. A large yet biased benchmark can still mislead; a small yet honestly characterized benchmark tells the team exactly what to test next.
