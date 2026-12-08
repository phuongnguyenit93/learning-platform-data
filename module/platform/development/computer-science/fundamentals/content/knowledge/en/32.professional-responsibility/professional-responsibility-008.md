# Honesty with Measurements, Evidence Limits, and Conclusion Certainty

In computer science, we routinely evaluate solutions with numbers: how fast an algorithm runs, how much memory it uses, how many requests an API serves, how many errors occur, what percentage of learners finish a lesson, or how often a model predicts accurately. Numbers support evidence-based decisions, yet easily create a **false sense of precision** when measurement methods are unclear, data is cherry-picked, or conclusions outrun the evidence.

A claim like "30% faster" lacks enough context to trust: faster where, on which data, on what machine, compared to which version, by which metric, across how many runs, and with how much variance? Similarly, "the model achieved 98% accuracy" does not show whether it misses critical cases or harms users.

This lesson belongs to the **Professional Responsibility** topic of **COMPUTER_SCIENCE_FUNDAMENTALS**. It connects computational thinking, information representation, logic, algorithms, data structures, and complexity to measurement across operating systems, networks, databases, software products, and real-world problems. Responsible engineers must **measure the right target, disclose test conditions, interpret limits accurately, and never turn hypotheses into guaranteed facts**.

After this lesson, learners will be able to:

- Distinguish measured facts, estimates, assumptions, inferences, and conclusions.
- Specify exact metric definitions, units, denominators, time windows, subjects, and collection methods.
- Spot measurement error, selection bias, missing data, confounders, and how aggregates conceal differences.
- Grasp fundamentals of confidence intervals, statistical significance, practical significance, and correlation vs. causation.
- Design and report honest, reproducible algorithm benchmarks, system performance tests, or product experiments.
- Write conclusions calibrated to evidence while explicitly stating unknowns, scope, and next verification steps.

## 1. Measurements Do Not Speak for Themselves

A technical claim typically spans four layers:

| Layer | Online Learning System Example | What to Verify |
| --- | --- | --- |
| **Raw observation** | One API call took 120 ms on a client timer. | Where was the timer placed? Clock precision? Network state? |
| **Metric or statistic** | Median response time across eight requests was 120 ms. | Which eight requests? How was median computed? Were any dropped? |
| **Interpretation** | Across these eight runs, the new version had a lower median than the old one. | Were conditions comparable? Are there confounders? |
| **Actionable conclusion** | Roll out the new version to everyone. | Is there evidence on errors, real load, cost, and user impact? |

Errors happen when jumping too fast from one layer to the next. "Lower median over eight runs" does not prove "always faster," much less "users are definitely happier."

**Evidence** consists of observations, figures, calculations, or artifacts that support or refute a claim. A **conclusion (claim)** is what we assert about a system or the world. Sound conclusions match the **quality, coverage, and limits** of their evidence.

### 1.1. Layers of Certainty Differ

- **Mathematical definition or deduction:** given true premises, conclusions follow logically. For instance, a loop visiting each element of an array of length n once executes n iterations in the abstract model.
- **Test results:** the program returns expected outputs for tested inputs. This does not prove correctness across all possible inputs.
- **Empirical observation:** timings, errors, or behavior measured in one environment and time window. Subject to system state and sampling.
- **Statistical estimation:** using a sample to infer population behavior or future trends, carrying uncertainty tied to model and sampling design.
- **Causal hypothesis:** a change caused an observed outcome. Requires controlled designs or ruling out alternative explanations appropriately.

Saying "the algorithm has O(n log n) complexity" states an **asymptotic growth trend in a model**, not proof that runtime on every machine beats an O(n²) algorithm. For small inputs, constants, allocations, CPU caches, and implementations can reverse actual timings.

## 2. Define Metrics Before Viewing Results

A metric carries meaning only with an **operational definition**: concrete rules turning an abstract concept into a repeatable measurement.

For instance, "fast system" is vague. A sharper metric is: "time in milliseconds from when the app sends a GET progress request until the complete response arrives, measured client-side, across valid requests during the test window."

### 2.1. Six Mandatory Questions

1. **What is measured?** Metric name, exact formula, and how successes vs. failures are recorded.
2. **On which unit?** Users, sessions, requests, quizzes, devices, locations, or data slices.
3. **Units and precision?** ms, seconds, MiB, requests/sec, percent vs. percentage points; instrument resolution.
4. **What is the denominator?** All requests or only successful ones? Enrolled learners or active ones?
5. **When and where?** Time window, timezone, OS, network, load, hardware specs, software version.
6. **How are missing or anomalous cases handled?** Timeouts, nulls, failed retries, duplicates, outliers, and exclusion rules decided upfront.

| Goal | Misleading Definition | Verifiable Definition |
| --- | --- | --- |
| Improve API speed | "API is very fast" | Client-side median and p95 latency of the specified endpoint under defined payload and load. |
| Reduce errors | "Almost zero errors" | Count of 5xx responses divided by total valid requests in the window, stating timeout and retry rules. |
| Boost completion | "High completion rate" | Assigned learners completing within 7 days divided by total eligible assigned learners per experiment rules. |
| Cut memory use | "Uses less RAM" | Resident set size or peak heap per tool definition on identical inputs and environment. |
| Measure model accuracy | "98% accurate" | Metric, predicted classes, independent test set, label distribution, and handling of inconclusive cases. |

Never swap **rates**, **percentage points**, and **absolute counts**. Moving completion from 40% to 44% is a **4 percentage-point** rise, equivalent to a **10% relative increase** over the 40% baseline. Writing "increased by 10 percentage points" is wrong.

### 2.2. Denominators Can Change the Whole Story

Suppose an app receives 1,000 requests: 950 succeed, 30 return errors, and 20 time out.

- Success rate over **all requests**: 950/1,000 = 95%.
- Success rate over **responded requests**: 950/980 ≈ 96.94%.

Neither arithmetic is wrong, yet they answer **different questions**. Reporting "96.94% success" without noting 20 dropped timeouts paints a rosier picture than real user experience.

For latency, measuring only successful requests while dropping timeouts can make average latency look better even as users suffer more failures. Always report **response times alongside error and timeout rates**.

## 3. Accuracy, Precision, and Error Sources

In measurement, **accuracy** reflects closeness to the true or reference value, whereas **precision** reflects repeatability across repeated measurements. The two are distinct.

For example, a latency tool repeatedly reporting around 100 ms (high precision) might silently add 20 ms of instrumentation overhead to every sample (low accuracy). Conversely, noisy measurements can scatter widely even when their mean sits near the true value.

Common error sources:

| Source | Manifestation | Mitigation or Description |
| --- | --- | --- |
| **Systematic bias** | Tool consistently adds startup overhead or skips a processing step. | Audit measurement boundaries, calibrate, compare against a reference tool. |
| **Random noise** | Timings fluctuate with CPU scheduling, network jitter, or cache state. | Repeat runs, inspect distributions, document conditions and uncertainty intervals. |
| **Resolution limits** | Clock distinguishes only down to a minimum tick. | Use appropriate monotonic clocks for durations; avoid reporting excess digits. |
| **Recording skew** | Dropped logs, duplicate retries, or timezone mismatches. | Attach event IDs, monitor data loss, synchronize and reconcile records. |
| **Observer effect** | Profilers or tracing add runtime overhead. | Measure overhead; separate diagnostic profiling from clean benchmarks. |
| **Environment drift** | Differences in hardware, load, library versions, or cache warmth. | Control or log changing variables; test multiple environments to generalize. |

### 3.1. Do Not Report False Precision

If a device measures accurately only to ~1 ms, displaying "123.456789 ms" creates an illusion of precision that does not exist. Even when software prints extra digits, **those digits do not reflect measurement reliability**.

Distinguish:

- **Resolution:** smallest increment an instrument displays or detects.
- **Accuracy:** distance to the true value; requires a reference or proper evaluation.
- **Variability:** spread across repeated runs or subjects.
- **Uncertainty:** plausible range for a value or conclusion under chosen assumptions and methods.

Instead of writing merely "mean 127.321 ms," state sample count, sampling method, dispersion, and scope. For performance metrics, latency distributions typically skew heavily toward large values; **medians and percentiles** are often more informative than means alone.

## 4. Understand Distributions Before Summarizing

Suppose latency for 8 requests (in ms) is:

~~~text
60, 62, 64, 65, 66, 68, 70, 300
~~~

We obtain:

- **Arithmetic mean:** 755/8 = 94.375 ms.
- **Median:** (65 + 66)/2 = 65.5 ms.
- **Maximum:** 300 ms.

Reporting only the median hides that one request took 300 ms. Reporting only the mean obscures that most requests cluster around 60–70 ms. Choose **a summary suite matching the purpose**, rather than cherry-picking whichever number flatters the product.

The **95th percentile (p95)** is typically understood as a threshold not exceeded by roughly 95% of observations under a chosen quantile method. Percentile interpolation differs across libraries, especially on small samples; with just 8 samples, p95 is unstable and insufficient for claims about distribution tails. When reporting p95/p99, specify sample size and calculation method; studying tail latency requires adequately representative volume.

### 4.1. Never Discard Outliers Arbitrarily

The 300 ms value could be:

- A proven measurement fault, such as clock jumps or duplicate log ingestion.
- A request genuinely hitting contention, GC pauses, slow queries, or weak networks.
- A case belonging to a user group currently underrepresented in benchmarks.

Only the first case offers a valid reason for exclusion under **predefined data-quality rules**, and excluded counts must still be disclosed. The other two reveal valuable truths about the system. Never silently drop an "outlier" simply because it worsens the chart.

### 4.2. Charts and Visuals Must Also Be Honest

Charts can make tiny differences look dramatic via truncated vertical axes, or hide major shifts behind overly wide scales. Always label axes, units, timeframes, sample sizes, and aggregation methods. For bar charts showing absolute magnitudes, zero-based axes help avoid distortion; for time series or inspecting small deltas, truncated axes can be useful **when clearly labeled and explained**.

## 5. Samples and Representativeness

A **sample** is the subset actually observed; the **target population** is the group we wish to draw conclusions about. The challenge is not only sample size, but whether the sample represents that population.

Critical biases:

- **Selection bias:** measuring only users with fast devices while generalizing to all users.
- **Survivorship bias:** analyzing only completed study sessions, ignoring users who quit due to lag or crashes.
- **Non-response bias:** mostly satisfied learners answer surveys; responses fail to represent the full cohort.
- **Temporal bias:** benchmarking at off-peak hours while extrapolating to peak traffic.
- **Assignment skew:** testing the new build on new users while leaving veterans on the old build.
- **Systematic missingness:** weak-network devices drop telemetry events more often, making recorded logs appear artificially "fast."

**Repeating measurements does not fix bias.** Running 1,000,000 trials on an idle server does not prove the system responds identically under concurrent user load.

### 5.1. Aggregates Can Mask Subgroup Differences: Simpson's Paradox

Suppose teaching methods A and B are tested across easy and hard lessons:

| Method | Easy Lessons: Completed | Hard Lessons: Completed | Overall Total |
| --- | --- | --- | --- |
| A | 81/90 = **90%** | 3/10 = **30%** | 84/100 = **84%** |
| B | 19/20 = **95%** | 32/80 = **40%** | 51/100 = **51%** |

B has a higher completion rate **within both easy and hard lesson groups**, yet a lower overall rate because B had far more learners in the hard-lesson group. This illustrates **Simpson's paradox**: subgroup trends can differ or reverse upon aggregation due to group composition.

This table **does not prove** B is causally superior, because group assignment, learner skill, and other factors are uncontrolled. It proves **denominators and subgroup mix** must be disclosed before comparing aggregate numbers.

When aggregating data, inspect purpose-relevant slices: lesson types, devices, network regions, load tiers, software versions, or accessibility settings. Still, avoid slicing into dozens of tiny subgroups only to publish whichever slice looks best; that introduces selective-reporting bias.

## 6. Correlation Does Not Imply Causation

If data shows learners who watch more videos earn higher scores, we can state **the two variables are associated in the observed dataset**. We cannot immediately conclude **watching videos causes higher scores**.

Alternative explanations include:

- More motivated learners both watch more videos and score higher.
- Learners with stronger prior backgrounds engage with videos differently.
- The platform recommends different videos to different learner cohorts.
- Telemetry captures complete logs only for active learners.

Factors influencing both the variable of interest and the outcome are **confounders**. Measuring causal impact requires an appropriate design: randomized experiments when feasible and ethical, controlled conditions, confounder analysis, or observational causal inference with explicit assumptions.

~~~mermaid
flowchart LR
    M["Learning motivation"] --> V["Videos watched"]
    M --> S["Test scores"]
    V -. "Potential effect to verify" .-> S
~~~

The dashed arrow denotes an **unverified hypothesis**, not a proven fact. The graph reminds us that observing V rise alongside S does not separate V's effect from M's.

### 6.1. Distinguishing Descriptive, Predictive, and Causal Questions

| Question Type | Example | Required Evidence |
| --- | --- | --- |
| **Descriptive** | How many learners completed lessons last month? | Audited observational data and clear metric definitions. |
| **Predictive** | Which learners are likely to complete next week? | Model evaluated on matching data with error metrics. |
| **Causal** | Does changing the UI raise completion rates? | Experiment or causal design with valid assumptions and checks. |

A model with strong **predictive** accuracy does not reveal how to **intervene** to change outcomes. Strong predictive features may not be root causes or may not be safely/ethically modifiable.

## 7. Uncertainty and Confidence Intervals

With finite samples, statistical results carry **sampling uncertainty**. Drawing a new sample under the same protocol yields slightly different estimates. Express uncertainty using confidence intervals or other model-appropriate tools.

### 7.1. Small A/B Test Example

Suppose two independent cohorts are assigned to UI A and UI B, 100 eligible learners each, all tracked through the deadline.

- Group A: 51/100 completed, rate **51%**.
- Group B: 55/100 completed, rate **55%**.
- Difference (B minus A): **4 percentage points**.
- Relative lift over A: \(4/51 \approx 7.84\%\).

We can state confidently that **within the observed sample**, B scored 4 percentage points higher than A. We should not yet conclude B is definitively better for the broader population.

Under independent-sample assumptions and a normal approximation for the difference of two proportions, the standard error is:

\[
SE \approx \sqrt{\frac{0.51(1-0.51)}{100}+\frac{0.55(1-0.55)}{100}}
\approx 0.0705.
\]

The approximate two-sided 95% confidence interval for \(p_B-p_A\) is:

\[
0.04\ \pm\ 1.96\times 0.0705
\approx [-0.098,\ 0.178].
\]

This represents an **estimated range from -9.8 to +17.8 percentage points**. Because the interval spans 0 and negative values, **this sample alone provides insufficient evidence to conclude B improves completion** under this analysis. This is an illustrative approximation, not a substitute for rigorous experimental design, proper sampling, hypothesis testing, and data checks.

### 7.2. Interpreting "95% Confidence Interval" Correctly

In frequentist terms, a **95% confidence interval procedure**, repeated across many samples under stated assumptions, produces intervals containing the true fixed population parameter roughly 95% of the time in the long run. Avoid mechanically stating "once calculated, there is a 95% probability the fixed parameter lies inside this specific interval" under a frequentist framework. Assigning direct probability statements to parameters belongs to another framework, such as Bayesian credible intervals with explicitly stated priors and models.

Interval reliability also hinges on sampling design, independence, model assumptions, data completeness, and whether analysis was chosen post-hoc after peeking at outcomes. **A narrow interval built on a biased sample does not become strong evidence merely by being narrow.**

### 7.3. P-values, Statistical Significance, and Practical Significance

- A **p-value** in a test is the probability, assuming the model and null hypothesis hold, of observing a test statistic at least as extreme as seen. It is **not** the probability that the null hypothesis is false.
- **Statistical significance** is the outcome of a decision rule under specific assumptions and thresholds. It does **not** prove the effect size is large or worth shipping.
- **Practical significance** asks whether an effect is large enough, stable enough, and valuable enough to alter decisions after weighing costs, risks, and user experience.
- **Absence of evidence of difference** does not prove two options are equivalent. Claiming equivalence or non-inferiority requires dedicated test designs and equivalence margins.

For example, a 1 ms speedup matters greatly for a routine running billions of times daily, yet barely registers in a user workflow taking several seconds. Conversely, cutting errors by 0.1% can be huge for critical services handling millions of requests.

### 7.4. Multiple Comparisons Inflate False Discoveries

If a team tests 30 variants, peeks continuously, and publishes only the apparent winner, chance fluctuations look like real wins. Practices to avoid:

- Picking thresholds or stopping rules after seeing results while reporting them as pre-planned.
- Testing many metrics and slices, then highlighting only flattering ones.
- Publishing only the fastest benchmark run.
- Changing formulas or dropping unfavorable rows without disclosure.

Pre-specify the **primary metric, hypothesis, sample size or stopping rule, exclusion criteria, and planned analyses**. When new findings surface during exploration, label them **exploratory analysis** and verify on independent data where needed.

## 8. Reading Model Evaluation Metrics Properly

A classifier may advertise "98% accuracy" while still issuing many false alarms or missing critical cases. We must inspect class distributions and which error type carries heavier consequences.

Suppose out of 1,000 requests, 50 genuinely require review and 950 are normal. A model produces:

| | Actually Needs Review | Actually Normal |
| --- | ---: | ---: |
| **Model alerts** | TP = 45 | FP = 15 |
| **Model stays silent** | FN = 5 | TN = 935 |

Then:

\[
\text{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}=\frac{980}{1000}=98\%.
\]

\[
\text{Precision}=\frac{TP}{TP+FP}=\frac{45}{60}=75\%.
\]

\[
\text{Recall}=\frac{TP}{TP+FN}=\frac{45}{50}=90\%.
\]

**Interpretation:** the model is 98% accurate on the test set, yet **a quarter of its alerts are false** (15/60) and it **misses 10% of cases genuinely needing review** (5/50). Which error matters more depends on purpose and FP/FN costs. In user-facing systems, false alerts can cause friction or unfair treatment.

A trivial classifier predicting "normal" on every case in this same dataset achieves **95% accuracy** yet **0% recall** for the review class. Thus, standalone accuracy fails to capture model quality.

Also verify clean train/test separation, test-set representativeness, how shifting class prevalence alters precision, how thresholds were chosen, and whether errors concentrate in specific user groups.

## 9. Benchmarking Algorithms and Systems Honestly

A benchmark is a structured experiment comparing performance. Separate **asymptotic complexity growth**, **empirical execution time**, **resource consumption**, and **output quality**.

### 9.1. Measuring via a Repeatable Protocol

1. **Define the question.** Example: does a query optimization cut latency on realistic datasets?
2. **Select metrics.** Client or server latency, p50/p95, throughput, errors, memory, CPU; which is primary?
3. **Specify workload.** Data volume, key distribution, read/write ratio, concurrency, and cache hit rate.
4. **Log conditions.** CPU, RAM, OS, database, config, code commit, network, schedule.
5. **Control variables.** Run comparisons under matched load, handle warm-up and caches per declared rules; alternate run order where feasible to reduce drift.
6. **Repeat adequately.** Collect enough iterations across windows to capture variance; never pick just the fastest run.
7. **Analyze results.** Report distributions, effect sizes, resource costs, uncertainty, and error checks.
8. **Document anomalies.** Disclose any dropped runs, tooling faults, timeouts, environment shifts, and caveats.

For example, optimizing from O(n²) to O(n log n) promises slower growth for sufficiently large n, yet benchmarks must specify n ranges, data structures, constants, and memory. Results on n = 10 do not validate behavior at n = 10⁶.

### 9.2. Example Measuring Two API Versions

Suppose engineers record latency (ms) across 8 calls for old vs. new builds:

| Run | Old (ms) | New (ms) |
| ---: | ---: | ---: |
| 1 | 180 | 120 |
| 2 | 170 | 115 |
| 3 | 160 | 125 |
| 4 | 155 | 110 |
| 5 | 165 | 130 |
| 6 | 170 | 120 |
| 7 | 175 | 115 |
| 8 | 185 | 125 |

The old median is **170 ms**; the new median is **120 ms**. Observed median reduction is **50 ms**, or roughly **29.4%** relative to the old version. Verified in Python:

~~~python
from statistics import median

old_ms = [180, 170, 160, 155, 165, 170, 175, 185]
new_ms = [120, 115, 125, 110, 130, 120, 115, 125]

old_median = median(old_ms)
new_median = median(new_ms)
relative_reduction = (old_median - new_median) / old_median * 100

print(f"Old: {old_median:.1f} ms")
print(f"New: {new_median:.1f} ms")
print(f"Reduction: {old_median - new_median:.1f} ms")
print(f"Relative reduction: {relative_reduction:.1f}%")
~~~

This is an **illustrative dataset**, not a real benchmark. Eight calls cannot prove the new build runs 29.4% faster everywhere. Concurrency, warm-up, cache state, networking, payload size, error rates, and inter-run variance remain unknown. Nor should a drop between two **medians** be misread as "every individual request sped up by 29.4%"; those are distinct concepts.

**Appropriate phrasing:** "Across eight illustrative calls, median latency dropped from 170 ms to 120 ms (~29.4%). Further testing on representative workloads across multiple runs is needed to evaluate p95, errors, CPU, and memory before generalizing."

**Overstated claim:** "The optimization guarantees 29.4% faster speed for every user."

### 9.3. Throughput and Latency Are Not Interchangeable

- **Latency:** duration experienced by a single request.
- **Throughput:** work completed per unit time, e.g., requests/second.
- **Concurrency:** number of tasks actively executing or queued in the system.
- **Error/timeout rate:** share of tasks failing completion criteria.

Higher throughput can still leave individual users waiting longer if queues grow. Near resource saturation, p95/p99 latency can spike sharply even before average times budge. Performance claims must specify **target, load, and constraints**, not merely "faster."

## 10. Evidence Traceability and Re-verifiability

Data and calculations should carry **provenance** so others can audit conclusions. This is central to professional responsibility, especially when reports guide rollouts, staff reviews, user classification, or resource allocation.

A measurement record should contain:

| Component | Details to Record |
| --- | --- |
| Question and hypothesis | What is tested; what constitutes an improvement. |
| Subjects and sampling | Who/what was measured; time window; scope; group mix; missing data. |
| Metric definition | Numerator, denominator, units, formulas, windows, exclusion rules. |
| Versions | Commit, config, datasets, schema, tools, and environment involved. |
| Raw records or references | Data sufficient for verification within privacy and retention bounds. |
| Processing steps | Cleaning, grouping, normalization, timeouts, duplicates, outliers. |
| Results | Sample counts, statistics, deltas, distributions, uncertainty bounds as appropriate. |
| Limitations | Unmeasured aspects, unresolved biases, coverage gaps. |
| Conclusion and decision | Precisely what evidence supports, who approved, and how it will be re-verified. |

A machine-readable summary might look like:

~~~yaml
experiment_id: lesson-cache-benchmark
goal: Compare progress-read API latency after cache change
primary_metric: median_client_latency_ms
sample_size_per_variant: 8
scope: Illustrative workload, not production data
old_median_ms: 170
new_median_ms: 120
observed_relative_reduction_percent: 29.4
uncertainty: Confidence interval not estimated; small sample
limitations:
  - p95 not reliably measured yet
  - Concurrency and error rates untested
  - Not tested across varied network environments
claim: Lower median observed across 8 illustrative runs
~~~

This summary alone **is insufficient** to reproduce a real benchmark because it lacks full config and raw data; it illustrates writing bounded claims without hiding unverified gaps.

### 10.1. Preserving Evidence Does Not Mean Retaining All Personal Data

When learner data is needed, teams must balance traceability against privacy:

- Extract only fields needed for measurement; prefer aggregation or de-identification where feasible.
- Restrict access, enforce retention periods, and secure analytical datasets.
- Never drop emails, tokens, full submissions, or sensitive action histories directly into reports.
- Protect system secrets when sharing benchmarks while disclosing enough **methodology and conditions** for independent review.
- When slicing small groups, guard against inferring individual identities from aggregate statistics.

Keeping all logs indefinitely "for transparency" can create greater risk than benefit. Evidence archives can rely on references, versions, aggregates, and time-bounded datasets matched to risk and legal duties.

## 11. Forms of Dishonesty in Technical Reporting

| Practice | Why Problematic | Responsible Presentation |
| --- | --- | --- |
| Reporting only the fastest benchmark run | Hides variance and masks slow paths | Disclose measurement rules, run counts, distributions, and full stats. |
| Dropping timeouts silently from success rates | Shrinks denominator, inflating apparent success | Define denominator explicitly and report timeouts separately. |
| Claiming "A causes B" from correlation | Confounders or reverse causation may exist | State "A correlates with B in observed data"; propose causal tests. |
| Cherry-picking the lowest p-value across tests | Inflates false-positive rate | Disclose test count, pre-planned rules, and multiple-testing adjustments. |
| Claiming "no difference" on a non-significant test | Failing to detect a difference is not proof of equality | Report effect size, uncertainty interval, statistical power, and limits. |
| Highlighting accuracy while hiding rare classes | Masks high-impact FN/FP counts | Report confusion matrix, precision, recall, and class balance. |
| Omitting axes, units, or denominators on charts | Distorts perceived magnitude of change | Label axes, units, timeframes, sample sizes, and aggregation rules. |
| Treating large sample size as proof of accuracy | Large samples can still suffer systematic bias | Audit sampling method and coverage alongside sample size. |
| Reporting totals while omitting key subgroups | Conceals subgroup disparities or Simpson's paradox | Inspect and report well-justified subgroup breakdowns. |
| Stating certainty despite untested assumptions | Hides risks from decision-makers | State assumptions, edge cases, confidence levels, and verification plans. |

**Honesty with measurements** does not require perfect evidence every time. It requires **stating accurately what is known, flagging what remains unknown, and never hiding adverse findings**.

## 12. Calibrating Conclusions to Evidence Strength

Report writers should distinguish these statements:

- **Factual description of collected data:** "Across 1,000 logged requests from date X to Y, 20 timed out under criterion Z."
- **Bounded comparison:** "On this test workload, the new build's median latency was lower than the old build's; high-load behavior remains untested."
- **Estimate with uncertainty:** "Estimated completion-rate difference is 4 percentage points; approximate 95% confidence interval is -9.8 to +17.8 percentage points under stated assumptions."
- **Hypothesis requiring verification:** "Cache improvements may explain part of the latency drop; cache hits, load, and concurrent changes must be measured."
- **Conditional causal conclusion:** "In the randomized experiment executed and analyzed per plan, enabling feature X changed metric Y within the participating cohort and test conditions." Use only when methodology genuinely supports the claim.

A verifiable conclusion often follows this template:

> **Across [subjects, timeframe, and environment], using [metrics and methods], we observed [outcomes and variance]; this supports [bounded conclusion], while leaving [unknowns or assumptions] open.**

Do not cram every technical detail into one sentence for end users; pair executive summaries with methodological appendices. Crucially, **summaries must never contradict detailed evidence**.

## 13. Practice Scenario: Proposing a New Cache Rollout

An engineering team optimizing progress-read queries writes an initial summary:

> "The new version is 30% faster, improves learning experience, and is ready to ship immediately."

Supporting data consists solely of the eight measurements in Section 9.2. Let us audit this claim.

### 13.1. Evaluating Each Part of the Claim

**"30% faster"**: needs revision. Data shows the median of eight runs fell ~29.4%; there is no evidence of uniform speedup across all users or latency percentiles.

**"Improves learning experience"**: unmeasured directly. While plausible, experience also hinges on stability, error rates, usability, rendering speed, and feature quality.

**"Ready to ship immediately"**: is a **decision** needing broader criteria. We do not yet know whether cache changes serve stale data, break access permissions, bloat memory, raise errors, or degrade p95 under concurrent traffic.

### 13.2. Revised Report

> "Across an illustrative test set of eight requests per version, median response time dropped from 170 ms to 120 ms (~29.4%). This offers an encouraging initial signal under these test conditions. Variance, error rates, p95 latency, cache data freshness, and performance under representative load remain unverified. Before broad rollout, further benchmarking alongside functional, authorization, and data-consistency testing is required."

### 13.3. A Reasonable Verification Plan

1. Lock down definitions of latency, errors, timeouts, workload, primary metrics, and practical-significance thresholds.
2. Test correctness of cached progress reads after updates and permission revocations, beyond raw speed.
3. Build datasets and load profiles representing real devices, class sizes, and peak hours.
4. Benchmark old vs. new builds under comparable conditions; record iterations, configs, warm-up, run order, and anomalies.
5. Analyze full distributions and uncertainty intervals; report error rates, p95, and resource usage.
6. Roll out incrementally under monitoring if acceptance criteria pass, watching real feedback with rollback plans ready.

The intended deliverable is **a report clarifying what has been verified so owners can make sound decisions**, rather than manufacturing an optimistic story at all costs.

## 14. Self-Check Exercises

**Question 1.** A benchmark runs 1,000,000 times on a single idle machine and consistently reports low latency. Can we assert the API is fast for every user?

**Suggested answer:** No. High repetition reduces random noise in that single environment, yet does not address representativeness of devices, networks, load, or real data. Target populations and measurement conditions must be defined.

**Question 2.** Error rate was 2% last month and 1% this month. How much did it drop?

**Suggested answer:** Down **1 percentage point**; a **50% relative reduction** compared to the 2% baseline. Inspect denominators, total request counts, error types, and traffic differences before attributing causes.

**Question 3.** A model achieves 98% accuracy yet 75% precision on its alert class. Is there a contradiction?

**Suggested answer:** No. Accuracy spans all predictions; precision measures how many issued alerts are genuinely positive. When the alert class is rare, the two metrics can diverge sharply.

**Question 4.** A confidence interval for B minus A spans -9.8 to +17.8 percentage points. Does this prove B outperforms A?

**Suggested answer:** Not yet. The interval spans decreases, zero change, and increases. Conclusions also depend on design, assumptions, and computation methods; one cannot state "B is definitely better."

**Question 5.** What is wrong with trying 20 calculation variants, picking the prettiest result, and reporting only that one?

**Suggested answer:** Post-hoc cherry-picking inflates the risk of mistaking random noise for real effects. Disclose the exploration process, selection rules, and re-verify on independent data or apply appropriate multiple-comparison corrections.

**Question 6.** Within both easy and hard lesson groups, B beats A on completion, yet B's overall completion rate is lower. Is that impossible?

**Suggested answer:** No. Differing proportions of learners across groups can produce Simpson's paradox. Inspect sample composition and assignment rules; raw rates alone do not establish causal effects.

**Question 7.** Why must timeouts be reported alongside latency evaluations?

**Suggested answer:** If the slowest requests time out and get omitted from latency math, the system can look faster while user experience actually worsens. State latency scope and report failures and timeouts separately.

## 15. Checklist for Writers and Reviewers of Technical Reports

- [ ] Research questions, product goals, and intended claims are stated clearly.
- [ ] Every metric specifies definitions, units, numerators, denominators, and missing-data rules.
- [ ] Subjects, sampling methods, sample counts, timeframes, and measurement environments are disclosed.
- [ ] Data lineage, code versions, tools, configs, and processing steps exist for auditing.
- [ ] Distributions, variance, outliers, errors, and timeouts were examined—not just favorable figures.
- [ ] When inferential statistics are used, methods and assumptions are stated and uncertainty intervals interpreted accurately.
- [ ] Effect sizes are distinguished from p-values, statistical significance, and practical value.
- [ ] Causation is not inferred from correlation without a supporting design.
- [ ] Important subgroups and bias sources were checked; generalization limits are disclosed.
- [ ] Exploratory analyses, failed trials, and rule adjustments are reported transparently.
- [ ] Tables and charts clearly label axes, units, timeframes, formulas, sample sizes, and sources.
- [ ] Personal data and technical secrets are protected; extra data is not hoarded merely for metrics.
- [ ] Conclusions assert only what evidence supports, explicitly noting unknowns and verification steps.
- [ ] Rollout proposals weigh correctness, errors, user impact, costs, and control plans.

**Remember:** Measurements support reasoning; they never replace it. A computer science engineer's professional responsibility is ensuring **metrics are well-defined, evidence is traceable, and conclusions carry clear boundaries**. When uncertainty remains, the responsible path is describing that uncertainty and continuing verification—never presenting a number as absolute truth.
