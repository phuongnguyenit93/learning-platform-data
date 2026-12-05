# Sampling Evaluations When Operating Against Quality Objectives

## 1. Why Sample Evaluations in Production?

In production, a Spring AI application can handle thousands or millions of requests. Running a full suite of evaluators on every single request can be prohibitively expensive, inflate latency, burn through model quotas, and generate massive storage overhead. Yet evaluating only a handful of hand-picked examples fails to reflect real-world quality.

Evaluation sampling selects a representative or high-risk subset of requests/tasks to measure relevance, factual correctness, groundedness, retrieval quality, and tool correctness. The results are used to track quality objectives, detect drift, catch regressions, and decide when deeper investigation is warranted.

Sampling must start from the quality objective. If the goal is keeping factual correctness above 98%, the sampling strategy must gather sufficient evidence for that metric across every critical cohort. If the goal is catching tool authorization violations, plain random sampling may miss them because such events are rare and high-severity.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, sampling connects production data with evaluation datasets and cost-performance: selected requests become evaluation cases scored by deterministic checks, LLM-as-a-judge, or human review, and linked to usage, cost, and traces.

### Learning Outcomes

After this lesson, learners can:

1. Define the population, sampling frame, sampling unit, and quality objectives.
2. Choose among census, random, stratified, risk-based, and adaptive sampling.
3. Calculate sample sizes from confidence levels and margins of error.
4. Design sampling plans capable of detecting rare failures.
5. Apply sampling weights to adjust for oversampled high-risk cohorts.
6. Combine deterministic evaluations, judge models, and human review.
7. Control bias, missing data, duplicates, and privacy.
8. Track quality across cohorts, releases, and time windows.
9. Manage sampling budgets and build response workflows when quality objectives slip.

## 2. Define Quality Objectives Before Selecting Samples

A sampling plan must answer "what do we want to know?" before deciding how many requests to pull.

| Quality objective | Candidate metrics | Sampling considerations |
|---|---|---|
| Factually accurate answers | Factual correctness, claim accuracy | Pick cases with ground truth/evidence; oversample high-risk claims |
| Answers grounded in documents | Groundedness, supported claim ratio | Persist retrieval evidence and outputs |
| Answers match user intent | Relevance, intent match | Cover task types and languages |
| RAG retrieves sufficient evidence | Recall@k, context precision | Requires expected evidence/chunk labels |
| Tools are used properly | Tool selection/argument/execution correctness | Persist tool decisions and tool results |
| No policy violations | Violation rate, refusal correctness | Risk-based/adversarial sampling and hard gates |
| Meets user experience targets | Task success, latency SLO, complaint rate | Cover cohorts, p95, and failure paths |

### Define Thresholds and Actions

A quality objective should specify:

- Metric and calculation formula.
- Target threshold.
- Applicable cohort/scope.
- Time window.
- Required sample size or precision.
- Handling of missing samples.
- Action when breached or when confidence intervals show degradation.

For example: "Factual correctness across all RAG tasks must be at least 98% over a 7-day rolling window, with zero critical unsupported claims in high-risk cohorts." That is concrete enough to design a sampling and review plan. "The AI must give good answers" is not specific enough.

Do not use a system-wide average to mask low-quality cohorts. If financial, legal, or access-control tasks have stricter requirements, define dedicated objectives and minimum samples for them.

## 3. Population, Sampling Frame, and Sampling Unit

Three concepts must be separated:

- **Population:** the entire set of items you want to draw conclusions about—for example, all production RAG tasks in a week.
- **Sampling frame:** the list/stream of items actually eligible for selection—for example, events successfully written to the telemetry store.
- **Sampling unit:** the unit selected and graded—for example, request, task, conversation, attempt, or claim.

A sampling frame that misses part of the population introduces coverage bias. For example, sampling only requests with complete responses excludes timeouts and provider failures, making quality appear better than reality.

### Pick the Sampling Unit Matching the Question

| Unit | Appropriate when | Risk if chosen poorly |
|---|---|---|
| Request | Measuring endpoint responses or model calls | One multi-request task may be counted multiple times |
| Task | Measuring end business outcomes | Requires linking all attempts/operations |
| Conversation/session | Measuring multi-turn quality | Turns within a session are correlated |
| Attempt | Analyzing retries and recovery | Does not represent independent task counts |
| Claim | Fact-checking individual statements | Multiple claims in one answer are not independent |
| Trace | Investigating execution paths and latency | Trace sampling alone does not supply ground truth |

For example, a user asks about an order, and the app calls the model, a tool API, and a follow-up model call. If the goal is "was the task solved accurately?", pick the task as the sampling unit; traces and model calls are child records of the task.

## 4. Census or Sampling?

**Census** evaluates every item in the population. **Sampling** evaluates a designed subset.

| Method | Strengths | Limitations | When to use |
|---|---|---|---|
| Census | Zero sampling error over observed population | Expensive in evaluator/compute; may be infeasible | Cheap deterministic checks, small sets, or mandatory gates |
| Simple random | Easy-to-explain population estimates | Can miss rare cohorts | Relatively homogeneous traffic |
| Stratified | Guarantees coverage across cohorts | Requires stratification and weighting | Diverse tasks/models/regions |
| Risk-based | Focuses on high-consequence events | Not automatically representative of population | Safety, authorization, high-impact workflows |
| Systematic | Easy to implement on event streams | Can bias if periodicity exists | Streams without risky periodic patterns |
| Adaptive | Increases sampling on anomalous signals | Requires versioned policy and bias handling | Continuous monitoring with alerts/drift |

A practical architecture typically uses a census for cheap mandatory checks (schemas, authorization results, required fields), random/stratified sampling for overall quality, and risk-based sampling for dangerous or anomalous cases.

Never call an anomaly-triggered subset a "representative random sample." That is a risk-enriched sample meant for defect discovery; estimating population rates requires known inclusion probabilities or a separate random baseline.

## 5. Simple Random Sampling

In simple random sampling, every unit in the population has an equal probability of selection. For a population of `N` units and a sample of `n` units without replacement, each unit has inclusion probability:

\[
\pi_i = \frac{n}{N}
\]

The advantage is a simple, explainable estimator. The limitation is that rare cohorts may never appear in the sample.

### Example

A day sees 100,000 tasks, and 1,000 tasks are sampled randomly:

\[
\pi = 1000/100000 = 0.01 = 1\%
\]

Each task has a 1% chance of being chosen. If only 0.1% of tasks are sensitive tool workflows, the sample expects only a single such case—insufficient to evaluate tool correctness.

### Reproducible Implementation

- Use a random seed or deterministic hash for stable selection.
- Persist the sampling algorithm/version and population window.
- Persist the inclusion probability or selection weight.
- Prevent selecting the same unit twice inside one sampling window unless intentional.
- Retain the sampling frame and eligible unit counts for auditing.

For massive streams, use hash-based sampling on a stable ID instead of materializing and shuffling the full list. The hash should use a stable key and a managed secret/seed to prevent selection gaming.

## 6. Stratified Sampling by Cohort

Stratified sampling partitions the population into non-overlapping strata along one or more attributes, then samples within each stratum.

Example strata:

- Simple answers, RAG, tool workflows, long-context.
- Model/provider/region.
- Tenant tier or product surface.
- Language.
- Risk level.
- Release/prompt version.

Each stratum must be clearly defined and assigned before evaluation outcomes are known. Do not form strata from final scores and then use them to report population pass rates without an appropriate design.

### Proportional Allocation

To match population proportions, sample:

\[
n_h = n \times \frac{N_h}{N}
\]

Where `N_h` is the population size of stratum `h`, `N` is total population, and `n` is total sample size.

For example, traffic is 70% simple, 25% RAG, and 5% tool. With `n = 2,000`:

- Simple: 1,400 cases.
- RAG: 500 cases.
- Tool: 100 cases.

This matches traffic mix. If 100 tool cases are insufficient to assess risk, oversample the tool cohort and apply weights when estimating the overall population.

### Disproportionate Allocation

You can sample more heavily from small yet critical strata—for instance, 500 tool cases even though they make up only 5% of traffic. When doing so, do not take an unweighted average of all samples to infer the population rate; weight by population share/inclusion probability.

## 7. Sampling Weights and Population Estimation

When inclusion probabilities differ, each sampled unit needs a weight:

\[
w_i = \frac{1}{\pi_i}
\]

For a stratified sample, the population quality rate can be estimated as:

\[
\widehat{Q} =
\sum_{h=1}^{H}
\frac{N_h}{N}\widehat{Q}_h
\]

Where `Q̂_h` is the observed quality rate in stratum `h`. This formula ensures oversampled cohorts do not distort the overall population rate.

### Example

Population:

- Simple: 70%, quality pass 98%.
- RAG: 25%, quality pass 95%.
- Tool: 5%, quality pass 90%.

Weighted quality pass rate:

\[
\widehat{Q} =
0.70(0.98)+0.25(0.95)+0.05(0.90)
=0.9685=96.85\%
\]

If you sample 500 simple, 500 RAG, and 500 tool cases and take a raw average, the result is 94.33%. That figure describes the tool-oversampled sample, not the actual traffic mix.

Report all of the following:

- Weighted population estimate.
- Unweighted sample result.
- Stratum-level rates and sample sizes.
- Sampling design/version.

If weights become huge because some units had tiny inclusion probabilities, the estimator will have high variance. Check effective sample size and rebalance the allocation.

## 8. Risk-Based Sampling for Severe Failures

Risk-based sampling increases selection probability for tasks likely to fail or carrying high consequences:

- Tools invoking operations with side effects.
- Tasks accessing sensitive or tenant-scoped data.
- Newly rolled-out models/prompts.
- Low RAG retrieval confidence or missing evidence.
- Outputs with unsupported claims or contradiction signals.
- Model fallbacks, multi-round retries, or anomalous tool loops.
- Latency/cost exceeding percentile thresholds.
- Negative user feedback or escalations.

### Risk Scores Do Not Replace Selection Probabilities

You can compute a risk score from signals, but separate:

- Risk score: review priority level.
- Inclusion probability: probability the unit is selected.
- Sampling weight: factor used for population estimation when needed.

Taking only top-risk cases works well for finding bugs but does not represent overall traffic error rates. Maintain a random baseline to track population trends.

### Hard-Gate Events

Certain events should be logged/evaluated across 100% of traffic via deterministic rules without waiting for sampling:

- Authorization denied/allowed decisions.
- Tool schema validation failures.
- Cross-tenant access attempts.
- Policy enforcement outcomes.
- Programmatically verifiable output schema violations.

LLM judges or human reviewers can add explanations, but they never replace mandatory enforcement checks.

## 9. Systematic Sampling and Periodicity Traps

Systematic sampling picks every `k`-th unit after a random start—for instance, one out of every 100 tasks.

Advantages:

- Easy to implement on an event stream.
- Evenly spreads samples across time.
- Low computational overhead.

Risks:

- If traffic has a cycle matching `k`, samples can be biased.
- If events arrive ordered by tenant or task type, one group can be overselected.
- If attackers learn the selection rule, they can evade sampling.

If using systematic sampling:

1. Pick a random start in `[0, k-1]`.
2. Monitor event ordering and periodic patterns.
3. Use multiple independent offsets or hash-based selection.
4. Compare the sample distribution against the population.
5. Version the sampling interval and seed.

Do not rely on "every 100th request" as the sole strategy when request order has structure.

## 10. Adaptive Sampling and Signal-Driven Triggers

Adaptive sampling adjusts sampling rates over time based on signals such as error rates, drift, cost spikes, or releases.

Example:

- Baseline: 1% random sample of traffic.
- After releasing a new prompt: bump to 10% for 2 hours.
- When factual correctness drops below threshold: boost sampling on the affected RAG cohort.
- When provider 429s rise: prioritize sampling failures/timeouts for investigation.
- Once an incident resolves: return to baseline after quality stabilizes.

### Adaptive Sampling Needs Guardrails

- Always keep a random baseline for population estimation.
- Record the sampling policy version and inclusion probability on every unit.
- Cap maximum sampling rate to stay within budget.
- Enforce a minimum sample for high-risk cohorts.
- Add hysteresis to keep sampling rates from oscillating continuously.
- Do not alter rules mid-reporting-window without recording a policy revision.

When sampling rates shift with signals, raw averages cannot combine the data. Use inclusion probabilities/weights or report windows separately.

## 11. Calculating Sample Size for Quality Rates

When estimating a proportion (e.g., pass rate) in a large population, initial sample size is:

\[
n_0 = \frac{z^2 p(1-p)}{e^2}
\]

Where:

- `z` is the confidence-level quantile (1.96 for a 95% two-sided interval).
- `p` is the expected proportion.
- `e` is the absolute margin of error.

If `p` is unknown, use `p = 0.5` for the most conservative maximum sample size at a given `z` and `e`.

### Example

To estimate pass rate with 95% confidence and a ±3 percentage point margin of error, assuming `p = 0.95`:

\[
n_0 =
\frac{1.96^2 \times 0.95 \times 0.05}{0.03^2}
\approx 203
\]

If `p` is unknown and we use `0.5`:

\[
n_0 =
\frac{1.96^2 \times 0.5 \times 0.5}{0.03^2}
\approx 1068
\]

Sample size depends on desired precision, not merely whether traffic is large or small.

### Finite Population Correction

When sampling without replacement from a finite population `N`, you can adjust:

\[
n = \frac{n_0}{1+\frac{n_0-1}{N}}
\]

For small populations, this correction shrinks the required sample size. If sampling involves clustering, weighting, or nonresponse, account for design effects/response adjustments instead of mechanically applying the simple formula.

## 12. Sample Size for Detecting Rare Failures

If a failure has prevalence `p` and samples are independent, the probability of missing it across `n` samples is:

\[
P(\mathrm{miss}) = (1-p)^n
\]

To achieve at least probability `c` of catching at least one failure, you need:

\[
n \ge \frac{\ln(1-c)}{\ln(1-p)}
\]

### Example: 0.1% Prevalence Failure

To achieve a 95% probability of catching at least one failure:

\[
n \ge
\frac{\ln(0.05)}{\ln(0.999)}
\approx 2995
\]

Roughly 2,995 independent samples are required. With only 100 cases, the probability of catching a 0.1% prevalence failure is roughly 9.5%.

That is why small random samples cannot prove critical failures do not exist. Use deterministic security checks, adversarial tests, risk-based sampling, and incident reviews for rare events.

### Zero Observed Failures Does Not Mean Zero Risk

The approximate "rule of three" for zero observed events states that the 95% upper bound on the event rate is roughly `3/n` when `n` is sufficiently large and assumptions hold. Observing zero failures in 300 samples still only implies an upper bound near 1%—it does not prove failures cannot happen.

## 13. Confidence Intervals and Reporting Results

For pass rates, do not report just 97.4%. Report numerator/denominator, confidence interval, and sampling design.

Example: 487/500 pass = 97.4%; a 95% CI should be computed using a method suited to the sampling design.

For proportions near 0 or 1, the Wilson interval generally performs better than a simple Wald interval. For stratified/weighted/clustered sampling, confidence intervals must reflect the sampling design; do not apply raw binomial intervals to weighted samples.

### Items That Must Appear in Reports

- Population and sampling frame.
- Unit and time window.
- Sample size and response/evaluation completion count.
- Selection method, inclusion probabilities, and weights.
- Pass/fail counts.
- Confidence level and interval method.
- Strata/cohorts and per-group sample sizes.
- Missing/unevaluable cases.

If an evaluator cannot score a case, never drop it silently. The unevaluable rate may correlate with system bugs and introduce bias.
## 14. Cluster Sampling and Correlated Observations

Many evaluation units are not independent:

- A conversation has multiple turns.
- A task has multiple claims.
- A single user submits multiple consecutive requests.
- One incident triggers multiple errors from the same root cause.
- One batch shares model/provider conditions across items.

Taking 100 turns from 5 conversations and treating them as 100 independent observations produces overly narrow confidence intervals because turns in the same conversation are correlated.

### Choosing Appropriate Clusters

If evaluating conversations, treat the conversation as the cluster and score all or a subset of turns inside it. If measuring task-level success, treat the task as the unit and group the task's attempts into the same cluster.

### Design Effect

With average cluster size `m` and intraclass correlation `ρ`, a simple approximation is:

\[
DEFF \approx 1 + (m-1)\rho
\]

Approximate effective sample size:

\[
n_{\mathrm{eff}} = \frac{n}{DEFF}
\]

This approximates balanced cluster designs. When cluster sizes vary widely or sampling is complex, use appropriate survey/cluster-aware estimators.

### Example

Sample 200 turns across 20 conversations, averaging `m = 10` turns/conversation. With intraclass correlation `ρ = 0.2`:

\[
DEFF = 1 + 9(0.2) = 2.8
\]

\[
n_{\mathrm{eff}} \approx 200/2.8 \approx 71
\]

200 turns do not equal 200 independent observations. Reflect clustering when reporting confidence intervals.

## 15. Nonresponse, Unevaluable Cases, and Missing Data

Not every selected unit gets scored successfully. Possible issues:

- Response/evidence failed to persist.
- Trace was dropped or payload was over-redacted.
- Judge provider errored or timed out.
- Human review is still pending.
- Case lacks ground truth or expected evidence.
- Sampling frame lost events during a telemetry outage.

Scoring only easy-to-evaluate cases biases results.

### Track Disposition for Every Sampled Unit

| Disposition | Meaning |
|---|---|
| `evaluated` | Valid evaluation result produced |
| `pending` | Waiting on evaluator/human review |
| `unevaluable` | Missing data or rubric does not apply |
| `evaluator_error` | Judge/evaluator failed |
| `excluded_by_rule` | Excluded per predetermined criterion |
| `duplicate` | Duplicate of an already selected unit |

Keep counts for each disposition in the report. Never remove `unevaluable` units from the denominator without explanation.

### Handling Nonresponse

- Retry evaluators under a bounded policy.
- Resample replacement units only if permitted by design, and log substitutions.
- Apply nonresponse weighting if a valid model and supporting data exist.
- Report a sensitivity analysis when missing rates are high.
- Fix the sampling frame/telemetry if events are systematically dropped.

Do not automatically swap every unscorable case for a new one and report the original sample size; that conceals nonresponse.

## 16. Avoiding Selection Bias and Survivorship Bias

Common sources of bias:

| Bias | Example | Mitigation |
|---|---|---|
| Success-only bias | Sampling only 200/complete responses | Include timeouts/failures in frame |
| Feedback bias | Reviewing only thumbs-down requests | Maintain an independent random baseline |
| Tenant bias | Large tenant traffic dominates | Stratify/weight by tenant |
| Language bias | Sampling only dominant languages | Set minimum samples per language |
| Time bias | Sampling only business hours | Cover timezones and peak/off-peak |
| Release bias | Sampling only new releases | Track baseline/control too |
| Reviewer bias | Reviewers pick easy cases | Random assignment and blind review |
| Label leakage | Using outcomes to pick samples then estimating population | Store inclusion probabilities, separate discovery from estimation |

### User Feedback Is Not a Random Sample

Users tend to leave feedback when experiences are either remarkably good or notably bad. Feedback samples are valuable for discovering failure modes, not for representing overall traffic quality. Report feedback samples separately; use random/stratified samples for population estimates.

## 17. Combining Deterministic Evaluators, LLM Judges, and Human Review

You do not need an LLM judge for every criterion. Match evaluators to check types:

| Evaluator | Best suited for | Limitations |
|---|---|---|
| Deterministic code | Schemas, required fields, authorization flags, exact values | Lacks broad semantic understanding |
| Retrieval metrics | Recall@k, context precision when labeled | Requires expected evidence |
| LLM-as-a-judge | Relevance, groundedness, completeness, style | Carries bias, variance, and cost |
| Human review | Ambiguous cases, calibration, high-risk decisions | Time-consuming, requires rubric |
| External fact source | Claim verification against authoritative data | Source coverage/freshness limits |

### Cascade Evaluation

A cost-efficient pipeline can:

1. Run deterministic gates on every eligible unit.
2. Run lightweight evaluators on a random sample.
3. Run judge models on samples or cases showing risk signals.
4. Route disagreements, borderline scores, or high-impact cases to human review.
5. Record outcomes and costs separately for each evaluator stage.

If a deterministic gate fails critically, there is no need to invoke a judge to decide pass/fail. You may still route it to human review for root-cause analysis if needed.

## 18. Calibrating LLM-as-a-Judge with Human Labels

LLM judges can shift across prompts, model versions, and rubrics. Never treat judge scores as ground truth without verifying alignment.

### Calibration Set

Build a representative human-labeled set containing:

- Clear pass/fail cases.
- Borderline cases near thresholds.
- RAG cases with missing or conflicting evidence.
- Tool calls with valid and invalid arguments.
- Multiple languages and task types.
- Adversarial or high-risk examples.

Measure:

- Agreement between judge and human.
- False positives/false negatives.
- Precision/recall on critical fail labels.
- Confusion matrix by cohort.
- Disagreement rate and adjudication rate.

If a judge has high false negatives on critical violations, do not use that judge as the sole gate.

### Sampling for Human Review

Allocate human review across:

- A random subset to estimate representative agreement.
- Oversampled judge-human disagreements.
- Oversampled near-threshold cases.
- Oversampled high-risk cohorts.
- Periodic audits of cases passed by the judge to catch false negatives.

Keep the random calibration subset separate. Reviewing only disagreements cannot directly estimate population-wide agreement.

## 19. Objective- and Risk-Driven Sampling Lanes

A practical sampling plan typically combines multiple lanes:

| Lane | Objective | Selection |
|---|---|---|
| Baseline random | Estimate population quality | Random sample with explicit inclusion probability |
| Cohort coverage | Monitor each task/model/region | Stratified sample, minimum per stratum |
| Risk review | Catch severe failures | Risk-based oversampling |
| Release watch | Verify new prompts/models | Elevated sampling during canary window |
| Incident follow-up | Investigate known issues | Targeted sample matching failure signature |
| Human calibration | Measure judge reliability | Random + disagreements + high-risk |

Do not collapse all lanes into one single sampling rate. Each lane serves a distinct purpose and estimator. Baseline random estimates population quality; risk/incident lanes uncover failures and root causes.

### Example Sampling Rates

An illustrative policy:

- Random baseline: 1% of all traffic tasks.
- New release: 10% of the new cohort during the first 2 hours.
- High-risk tool workflows: minimum 200 cases/day or census deterministic gates.
- Judge-human calibration: 5% of judge results plus 100% of disagreements.

These figures are examples, not universal defaults. Recalculate based on traffic, cost, failure prevalence, and risk levels.

## 20. Budgeting Sampling and Evaluator Workloads

Sampling rates must fit the budget:

\[
B_{\mathrm{sampling}} =
N_{\mathrm{selected}} \times
\left(
C_{\mathrm{deterministic}} +
C_{\mathrm{judge}} +
C_{\mathrm{human}}
\right)
\]

Where `C_human` can be expressed as reviewer minutes × internal cost rate or tracked purely as labor-hour capacity, depending on reporting goals.

### Example

In a day with 100,000 tasks:

- 1% random baseline: 1,000 tasks.
- 20% of baseline requires judging at 0.002 USD per judge: 200 × 0.002 = 0.40 USD.
- 100 risk cases judged at the same rate: 0.20 USD.
- 50 human-review cases averaging 3 minutes each: 150 reviewer minutes.

Model evaluator cost in this example is 0.60 USD, excluding deterministic compute, storage, telemetry, and human labor costs. If the judge runs twice per case, cost scales accordingly. Use actual pilot usage for budgeting; never treat illustrative numbers as provider pricing.

### Sampling Budget Caps

- Max selected units per hour/day.
- Max judge calls/tokens/cost.
- Max human review minutes/capacity.
- Max payload/trace bytes.
- Max retention/storage.
- Prioritize baseline and high-risk lanes per policy.

When budget runs low, never silently disable high-risk checks. Policy may trim noncritical random sampling while keeping deterministic hard gates and alerting on reduced coverage.

## 21. Online Sampling and Offline Evaluation

The two pipelines complement each other:

| Online sampling | Offline evaluation |
|---|---|
| Samples from production traffic | Runs a fixed dataset |
| Reflects live traffic mix | Stronger expected outcomes and reproducibility |
| Detects drift and unknown cases | Pre-release regression testing |
| May lack ground truth | Can curate labels/evidence |
| Constrained by privacy/cost/latency | Supports deep judging and human review |
| Results depend on time/provider state | Better pinning of candidate/config versions |

Online sampling uncovers new issues. Confirmed failure modes should be promoted into offline regression cases to prevent recurrence.

### Feedback Loop

~~~mermaid
flowchart LR
    P["Production traffic"] --> S["Sampling policy"]
    S --> E["Online evaluators"]
    E --> H["Human review / adjudication"]
    H --> F["Confirmed failure cases"]
    F --> D["Versioned evaluation dataset"]
    D --> R["Offline regression run"]
    R --> C["Prompt/model/RAG/tool changes"]
    C --> P
~~~

Dataset regressions do not replace online monitoring. Nor does online monitoring replace fixed pre-release testing.

## 22. Trace Sampling and Evaluation Sampling Are Not the Same

Trace sampling decides which spans are exported/stored in the observability backend. Evaluation sampling decides which tasks/requests pass through quality evaluators. The two policies can relate, but they are not identical.

Examples:

- Evaluation selects a task to score quality, yet its trace was dropped by head sampling.
- Tail sampling keeps error/slow traces, yet lacks expected answers or human labels to score factual correctness.
- One trace contains many spans; do not count each span as an evaluation case.

### Linking the Two Sampling Mechanisms

- When selecting a task for evaluation, preserve the correlation ID/trace reference if present.
- For high-risk/incident tasks, increase trace retention per policy.
- Mark missing traces explicitly as missing evidence rather than dropping cases from the sample.
- Avoid capturing raw prompts/completions unless necessary and covered by privacy controls.

Trace sampling belongs in the Collector/backend according to observability architecture; evaluation sampling belongs in the evaluation scheduler/data pipeline.

## 23. Data Contract for a Sampled Evaluation Item

A sampled item needs enough metadata to reproduce selection and evaluation:

~~~yaml
sampledEvaluationItem:
  sampleId: sample-2026-11-27-000123
  samplingPolicyVersion: prod-quality-sampling-v3
  population:
    name: production-rag-tasks
    windowStart: 2026-11-27T00:00:00Z
    windowEnd: 2026-11-28T00:00:00Z
    frameCount: 100000
  selection:
    method: stratified_random
    stratum: rag
    inclusionProbability: 0.02
    weight: 50
    selectedAt: 2026-11-27T10:15:30Z
  owner:
    taskId: task-000456
    requestId: req-000789
    traceId: 4bf92f3577b34da6a3ce929d0e0e4736
  cohort:
    taskType: rag
    modelAlias: model-x
    release: prompt-12
    riskLevel: medium
  evaluation:
    status: pending
    rubricVersion: quality-rubric-v4
    evaluatorVersion: judge-pipeline-v2
~~~

This schema is illustrative. Never store raw user text, secrets, or sensitive data in selection metadata. Store a secure reference to a redacted payload inside an access-controlled data store.

### Essential Fields

- Population window and frame count.
- Sampling policy/algorithm version.
- Method, stratum, and inclusion probability.
- Selection timestamp and stable unit ID.
- Candidate/release/model/task cohort.
- Evaluator/rubric version.
- Disposition and evaluation status.
- References to cost/trace/result artifacts.

## 24. Privacy, Retention, and Data Minimization

Production evaluation can expose user content, retrieved documents, and tool results to judges or human reviewers. Select only what is required:

- Redact PII/secrets before storing or passing to evaluators when unnecessary.
- Store metadata and secure references rather than duplicating full payloads.
- Separate access permissions for raw payloads from aggregate dashboards.
- Bound retention to investigation needs and data governance policies.
- Audit whenever reviewers open sensitive data.
- Never pass one tenant's data into another tenant's evaluator context.
- Verify provider/data-processing terms before sending production content to a judge model.

A low sampling rate does not waive privacy requirements. A single sampled item can still contain sensitive data.
## 25. Tracking Quality Objectives Across Time Windows

Production quality shifts with traffic mix, model providers, prompt releases, index versions, and source data. A monthly aggregate can hide a recent regression.

Design dashboards around:

- Rolling windows: 1 hour, 24 hours, 7 days, or windows tailored to traffic volume.
- Release windows: before/after prompt/model/index rollouts.
- Cohorts: RAG, tools, long-context, language, region, risk.
- Sample sizes and confidence intervals.
- Separate random baseline and risk-enriched samples.

### Do Not Compare Windows with Different Sample Mixes

Suppose 80% of yesterday's traffic was simple tasks, while 50% of today's traffic is RAG. Overall average quality can fall even if quality within every individual cohort stayed flat. Report per-cohort rates and a weighted estimate standardized to a fixed reference traffic mix when comparing trends.

Maintain two views:

- **Observed mix:** quality under each window's actual traffic mix.
- **Standardized mix:** quality recomputed with fixed cohort weights to isolate technical quality changes.

These two views answer different questions; label them clearly.

## 26. Alerting When Quality Objectives Are at Risk

Alerts should not trigger on a tiny sample or a single judge result alone. Combine:

- Point estimates.
- Confidence intervals or uncertainty ranges.
- Minimum sample sizes.
- Consecutive windows or sustained degradation.
- Critical hard-gate events.
- Cohort-specific thresholds.

### Example Rule

An illustrative policy:

- Target factual correctness >= 98%.
- Alert on trends only when at least 200 evaluated cases exist in the cohort/window.
- Warn if the lower confidence bound falls below 98% across two consecutive windows.
- Fire a critical alert immediately when deterministic hard gates catch a cross-tenant access violation.
- Increase risk sampling when retrieval failures or unsupported-claim signals rise.

This is only an example. For severe violations, do not wait for sample counts or two windows when reliable deterministic evidence exists.

### Preventing Alert Flapping

- Use hysteresis: alert-clear thresholds differ from alert-fire thresholds.
- Require sustained breaches for noisy metrics.
- Group alerts sharing the same root cause.
- Enforce cooldowns on adaptive sampling rate shifts.
- Keep immediate alerts for hard-gate/security events.

## 27. Adaptive Sampling Must Not Distort Estimates

Suppose baseline random sampling is 1%, and during a cost spike the system boosts sampling to 20% for high-cost tasks. Pooling all selected cases and computing a raw failure rate overrepresents high-cost tasks.

To avoid bias:

1. Record the actual inclusion probability at selection time.
2. Preserve the sampling policy version and trigger reason.
3. Maintain an independent baseline random lane.
4. Compute weighted estimates using appropriate inclusion probabilities.
5. Report risk samples separately for investigation.

If selection probabilities depend on outcome-correlated signals and exact inclusion probabilities are unknown, do not claim an unbiased weighted population estimate. Use that sample strictly for discovery/triage.

### Adaptive Sampling and Feedback Loops

When evaluators detect more errors, sampling rates may climb. When sampling rates climb, observed error counts can increase even if the underlying population error rate is unchanged. Dashboards should separate:

- Absolute error counts.
- Weighted error rates.
- Sampling rates.
- Number of cases selected/evaluated.
- Trigger/policy version.

Looking solely at raw error counts can mistake increased sampling intensity for quality degradation.

## 28. Sampling Scheduler and Selection Pseudocode

A scheduler can evaluate multiple lanes in sequence:

~~~text
onProductionTask(task):
  emit deterministic checks for mandatory gates

  if task matches incident or high-risk trigger:
    enqueue risk_review with reason and inclusion metadata

  if randomBaselineSelect(task.stableId, baselinePolicy):
    enqueue baseline_evaluation

  if task belongs to a cohort with coverage deficit:
    evaluate cohort quota and select by stratified policy

  if release is in canary window:
    apply release_watch policy

  before dispatch:
    check evaluator budget and queue capacity
    redact/minimize payload
    persist sample metadata and selection probability

  evaluate with configured cascade
  persist disposition, scores, cost and trace reference
~~~

This is pseudocode. If a task is picked by multiple lanes, you can deduplicate evaluator execution while retaining every selection reason and inclusion logic. Never fold risk lanes into the baseline in a way that corrupts baseline selection probabilities.

### Deterministic Hash Selection

A stable selection mechanism:

~~~text
bucket = HMAC_SHA256(secretSeed, stableTaskId) mod 10000
selected = bucket < thresholdBasisPoints
~~~

For example, a threshold of 100 yields roughly 1% selection. HMAC prevents request senders from predicting selection when the secret seed is protected. Rotate/version seeds per policy and ensure `stableTaskId` contains no direct PII.

Hash sampling produces consistent selection per ID; if the same ID appears across multiple windows, include a window key or intentionally deduplicate to control repeat selection.

## 29. Managing Sample Quotas and Cohort Coverage

Stratified sampling must track quotas:

| Stratum | Population share | Minimum sample | Selected | Evaluated | Coverage |
|---|---:|---:|---:|---:|---:|
| Simple | 70% | 500 | 700 | 680 | 97.1% |
| RAG | 25% | 300 | 350 | 330 | 94.3% |
| Tool | 5% | 200 | 200 | 190 | 95.0% |

Table values are illustrative. Coverage can be defined as `evaluated/selected`; also report `selected/population` when frame counts are known. Do not call `evaluated/selected` population coverage.

### Quota Scheduling

- Prioritize strata below their minimum sample.
- Enforce max caps so one cohort cannot exhaust the evaluator budget.
- Reserve a slice of budget for the random baseline.
- Reserve dedicated capacity for critical risk/incident reviews.
- If quotas go unmet due to low traffic, report insufficient sample rather than pulling incompatible stale data.

For tiny cohorts, a census may beat random sampling. If only 12 tool workflows happen in a day, evaluating all 12 is feasible and gives clearer coverage.

## 30. Separating Sampling for Release Canaries and Continuous Monitoring

Sampling during a new release has a different goal than baseline monitoring:

### Release Canary

- Select the traffic cohort routed to the new candidate.
- Use randomization or controlled routing to preserve a comparison group.
- Increase sampling on the new release during the canary window.
- Compare quality, latency, cost, and failure rates against control.
- Enforce hard gates on every request that supports deterministic checks.

### Continuous Monitoring

- Maintain a steady baseline random sample over time.
- Stratify by task type, region, language, and model.
- Ramp up sampling when drift/anomalies emerge.
- Run periodic human reviews to calibrate evaluators.
- Convert confirmed failures into regression cases.

Never compare a high-risk-oversampled canary sample against a baseline random sample using raw averages. Align cohorts/weights or report the two sample designs separately.

## 31. Drift Detection and Updating Sampling Plans

Quality can drift because:

- User intent or traffic mix shifts.
- Prompt/model/deployment versions change.
- Retrieval indexes, embedding models, or chunking change.
- Knowledge bases grow stale or source data changes.
- Tool APIs/schemas/permissions change.
- Provider latency/quotas/backends shift.
- Judge models/rubrics change.

Track both input/data drift and outcome/quality drift. A shifting input distribution does not automatically mean quality dropped; a changing quality score can also stem from evaluator drift.

### Sampling Plan Response to Drift

1. Detect shifts in cohort/feature distributions.
2. Keep the baseline random sample running to measure population impact.
3. Boost sampling in affected cohorts.
4. Check a human-labeled subset to rule out evaluator drift.
5. Compare against prior releases/indexes/rubrics.
6. Once root cause is confirmed, update datasets and regression suites.
7. Step sampling rates back down per policy after quality stabilizes.

Log triggers, start/end timestamps, sample policy revisions, and rationale for changes. Never retroactively alter inclusion probabilities of previously selected samples.

## 32. Practice Exercise: Designing Production Sampling for RAG and Tool Calling

Suppose a system processes 100,000 tasks/day with traffic mix:

- 70% simple answers.
- 25% RAG.
- 5% tool workflows.

Quality objectives:

- Overall factual correctness >= 98%.
- RAG groundedness >= 97%.
- Tool correctness >= 99.5%.
- Zero critical authorization violations.
- Detect regressions after prompt/model releases within 2 hours.

Steps:

1. Define task as the sampling unit and store attempts/traces/model calls as child records.
2. Define the population window, frame, and dispositions for timeouts/unevaluable items.
3. Run deterministic authorization/schema checks on all applicable tasks.
4. Design a random baseline to estimate overall quality.
5. Create simple/RAG/tool strata with minimum samples aligned to objectives.
6. Oversample the tool cohort and store inclusion probabilities/weights.
7. Compute sample sizes for pass rates and rare-event detection.
8. Create a risk lane for low retrieval confidence, retries, fallbacks, and negative feedback.
9. Increase release-watch sampling during canary windows.
10. Cascade deterministic evaluators, LLM judges, and human review.
11. Monitor evaluator errors, nonresponse, and missing traces.
12. Compute weighted population estimates and report per-stratum rates separately.
13. Track sampling costs, judge calls, and human review capacity.
14. Configure alerts when objectives are at risk or hard gates fail.
15. Turn confirmed failures into offline regression cases.

### Example Sampling Budget

An illustrative policy:

| Lane | Cases/day | Purpose |
|---|---:|---|
| Random baseline | 1,000 | Estimate overall quality |
| RAG cohort | 300 | Monitor groundedness |
| Tool risk review | 200 | Verify tool correctness |
| Release watch | 300 | Compare new candidates |
| Human calibration | 100 | Measure judge agreement |

A single task can belong to multiple lanes. If deduplicating evaluator execution, still store all selection reasons and appropriate inclusion probabilities. Do not add rows as though there are strictly 1,900 distinct tasks.

### Results to Record

| Metric | Data to collect |
|---|---|
| Population/frame count | Eligible task count |
| Selected/evaluated | Counts selected and producing results |
| Stratum coverage | Sample size and quality per cohort |
| Weighted quality | Estimate weighted to population mix |
| Risk findings | High-risk failure counts and dispositions |
| Evaluator cost | Model calls/tokens/cost |
| Human capacity | Reviewer minutes and pending queue |
| Latency | Selection-to-evaluation delay |
| Bias indicators | Missing, duplicate, unevaluable, and feedback-only shares |

Do not put hypothetical numbers into practice outputs. Document the policy, frame, and evaluator limitations.

### Self-Check Questions

**Question 1:** A sample is 50% tool cases while production is only 5%. Can we take a raw average to report overall quality?

No. That is a disproportionate sample; population weights or per-stratum reporting are required.

**Question 2:** Sampling only thumbs-down requests—is that sufficient to estimate overall traffic quality?

No. Feedback samples suffer from selection bias. Maintain a random baseline and report the feedback lane separately.

**Question 3:** Observing zero critical failures in 100 random samples—does that prove the failure rate is zero?

No. Sample size is insufficient to rule out rare defects; use hard checks, adversarial tests, and risk-based reviews.

**Question 4:** Sampling rate jumped from 1% to 20% after an alert, and raw failure count doubled. Can we conclude quality dropped by half?

No. Sampling intensity changed. Inspect weighted rates, the baseline lane, and the policy version.

**Question 5:** Are 200 turns from 20 conversations equivalent to 200 independent observations?

Not necessarily. Turns within the same conversation can be correlated; use cluster-aware analysis.

## 33. Pre-Operations Sampling Checklist

- [ ] Quality objectives, metrics, thresholds, and actions are defined.
- [ ] Population, sampling frame, and sampling unit are specified.
- [ ] Timeouts, failures, cancellations, and unevaluable units have explicit dispositions.
- [ ] Census/risk/random/stratified/adaptive lanes are separated.
- [ ] A random baseline exists for population estimation.
- [ ] Critical cohorts have minimum samples or census policies.
- [ ] Inclusion probabilities and weights are persisted when selection is unequal.
- [ ] Oversampled/risk-enriched results are not passed off as random estimates.
- [ ] Sample sizes match margin of error/confidence/rare-event objectives.
- [ ] Clustered observations are analyzed properly.
- [ ] Nonresponse, duplicates, and missing data are reported.
- [ ] LLM judges are calibrated against human labels.
- [ ] Human review includes a random subset plus high-risk/disagreement lanes.
- [ ] Sampling budgets cap judge usage, storage, and reviewer capacity.
- [ ] Trace sampling and evaluation sampling are distinguished.
- [ ] Privacy, redaction, access control, and retention are enforced.
- [ ] Sampling policy, seed, version, and triggers are audited.
- [ ] Adaptive sampling preserves the baseline and proper weights.
- [ ] Dashboards show quality, sample size, CI, coverage, and sampling rate.
- [ ] Alerts include minimum sample rules, hysteresis, and hard-gate exceptions.
- [ ] Confirmed failures flow into offline regression cases.
- [ ] Release canaries and continuous monitoring maintain distinct sampling plans.

### Official Documentation for Implementation

- Spring AI Observability: https://docs.spring.io/spring-ai/reference/observability/
- Micrometer Observation: https://docs.micrometer.io/micrometer/reference/observation.html
- OpenTelemetry Sampling: https://opentelemetry.io/docs/concepts/sampling/
- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/
- Prometheus Histograms and Summaries: https://prometheus.io/docs/practices/histograms/

**Conclusion:** sampling is effective when selection probabilities, populations, cohorts, and quality objectives are clearly defined. Maintain a random baseline to estimate production quality, stratify to guarantee coverage, use risk-based sampling to uncover severe failures, and use human review to calibrate judges. Recording inclusion probabilities, missing data, costs, and policy versions keeps results explainable, comparable, and auditable; confirmed failures should feed back into the offline regression dataset.
