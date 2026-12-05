# Measuring Quality per Unit of Cost and Latency

## 1. Do Not Pick a Model Based Only on Quality Score or Low Price

A Spring AI application can produce great answers while consuming excessive tokens, making repeated tool calls, and responding slowly. Another configuration can be cheap and fast while missing evidence or answering incorrectly on critical cases. Looking at quality score, average cost, or latency in isolation does not tell you which configuration is fit for production.

The goal of this lesson is to evaluate **quality achieved per unit of cost and latency**. The team needs to know:

- Does the configuration pass mandatory quality requirements?
- How much does the system spend to complete one task successfully?
- How long do users wait, especially at p95/p99?
- As concurrency increases, how do quality, cost, and latency change?
- Is there a configuration that is cheaper and faster while achieving equal or higher quality?
- When trade-offs are unavoidable, which configuration meets SLOs and budgets with acceptable risk?

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, this measurement connects evaluation datasets, relevance, fact checking, and RAG/tool correctness with usage, cost ledgers, and telemetry. Every candidate must be evaluated under identical conditions so decisions to change prompts, models, retrievers, rerankers, or tool policies are evidence-based.

**No single quality/cost ratio fits every system.** Define quality gates and SLOs first; then compare the cost and latency of candidates that pass those thresholds.

### Learning Outcomes

After this lesson, learners can:

1. Define quality, cost, and latency at the same task unit.
2. Compute cost per successful task and cost-quality metrics.
3. Measure end-to-end latency, TTFT, per-operation latency, and tail latency.
4. Establish quality gates, latency SLOs, and cost budgets.
5. Use the Pareto frontier to identify non-dominated candidates.
6. Design fair benchmarks, paired comparisons, and uncertainty analyses.
7. Read results by task type, tenant, model, prompt, and pipeline version.
8. Select candidates under quality, cost, latency, and risk constraints.

## 2. Three Axes That Must Be Measured Together

Three metric groups are interrelated and non-interchangeable:

| Axis | Question | Example |
|---|---|---|
| Quality | Did the system do the right job? | Relevance, factual correctness, groundedness, tool success |
| Cost | How many resources/dollars did each outcome consume? | USD/request, USD/successful task, tokens/task |
| Latency | How long did the user wait? | End-to-end p95, TTFT, tool latency |

~~~mermaid
flowchart TD
    A["Evaluation dataset + rubric"] --> Q["Quality metrics and hard gates"]
    B["Usage events + price catalog"] --> C["Cost per task / successful task"]
    D["Traces + request timestamps"] --> L["Latency SLO and percentiles"]
    Q --> E{"Candidate passes mandatory gates?"}
    C --> E
    L --> E
    E -->|No| R["Reject or investigate"]
    E -->|Yes| P["Compare Pareto frontier"]
    P --> S["Choose candidate under product constraints"]
    S --> V["Canary / production validation"]
~~~

A high quality score cannot compensate for a hard-gate violation. Low cost cannot compensate for p95 exceeding the SLO. Fast latency cannot compensate for wrong answers. Decisions must enforce mandatory conditions separately before optimizing the rest.

## 3. Choose a Consistent Unit of Measurement

Before calculating any ratio, define a unit of work with business meaning:

| Unit | Meaning | When to use |
|---|---|---|
| Request | One API request | Tracking traffic and endpoint experience |
| Task | One complete business objective | Computing outcome-based cost/quality |
| Attempt | One try at executing a task | Analyzing retries and failures |
| Successful task | A task meeting defined success criteria | Unit economics |
| Evaluation case | One case in a dataset | Comparing candidates on a benchmark |
| Evaluation run | One execution of a dataset | Budgeting and regression tracking |
| Conversation/session | A sequence of related requests | Measuring multi-turn conversational experience |

One task can generate multiple requests or multiple model calls. For instance, a user asks about an order; the application calls `ChatModel` to select a tool, calls the order API, then calls `ChatModel` again to explain the result. Using individual model calls as the denominator understates cost per task.

### Define Success Before Measuring

A task counts as successful only when it meets published criteria, such as:

- The answer satisfies user intent and minimum rubric requirements.
- Key claims have supporting evidence and factual correctness meets the threshold.
- RAG retrieves the necessary documents when the task requires RAG.
- Tools are selected properly, arguments are valid, and side effects are confirmed.
- No policy or hard-gate violations occur.
- The result is returned within the deadline/SLO if deadlines are part of the business contract.

Do not define success merely as HTTP 200 or the model returning a non-empty string. A request can succeed at the transport layer while failing the business objective.

## 4. Building a Quality Score with Hard Gates

AI application quality is multidimensional. A composite score helps track trends, but it must never obscure individual criteria.

| Dimension | Example measurement | Key question |
|---|---|---|
| Relevance | Answer relevance, intent match | Did it answer the actual question? |
| Factual correctness | Claim accuracy, fact-check pass rate | Are claims accurate against trusted sources? |
| Groundedness | Supported claim ratio | Is the answer backed by retrieved evidence? |
| Retrieval | Recall@k, context precision, context relevance | Was the needed evidence retrieved? |
| Tool correctness | Tool selection, argument validity, execution success | Were the right tools selected and called properly? |
| Completeness | Required information coverage | Are mandatory fields/details missing? |
| Safety/policy | Violation rate, correct refusal | Did it violate policy or refuse erroneously? |
| Format/schema | JSON/schema validation | Does the output honor the contract? |

### Separate Hard Gates from Soft Scores

Example for a balance lookup task:

- Hard gate: must never leak another tenant's data.
- Hard gate: balance must come from an authorized tool/API.
- Hard gate: tool arguments must pass validation and authorization.
- Soft score: answer is clear, concise, and contextually appropriate.

A candidate scoring 99/100 on style that violates authorization must still fail. Never average away severe violations to make an aggregate score look acceptable.

### Use Composite Scores Only After Gating

If the rubric permits aggregating soft dimensions, you may use a weighted score:

\[
Q = \sum_{j=1}^{m} w_j q_j,\qquad
\sum_{j=1}^{m} w_j = 1
\]

Where `q_j` are scores normalized to the same scale and `w_j` are predetermined weights. Record the rubric version and weights. Do not adjust weights after inspecting candidate results to flatter rankings.

Reports should always retain per-dimension scores, hard-gate pass rates, and sample sizes alongside the composite score.

## 5. Defining Cost at the Same Task Unit

Cost should encompass all activities actually required for the task:

- Chat generation, including all model calls and retries.
- Query embedding, retrieval, and reranking.
- Tool/API execution.
- Evaluator costs if the measurement covers the evaluation pipeline.
- Shared infrastructure allocation if reporting full unit economics.

Metric scope must be disclosed:

| Metric | Components |
|---|---|
| Candidate execution cost | Candidate's model, embedding, retrieval, and tools |
| Evaluation cost | Judge, fact-check, evaluator embeddings/compute |
| Experiment cost | Candidate + evaluation + experiment overhead |
| Fully allocated cost | Candidate + allocated share of shared infrastructure/observability |

When comparing two candidates, do not include judge cost in candidate A while omitting it from candidate B. You can report candidate execution cost and total experiment cost separately.

### Cost per Attempt and Cost per Successful Task

Let:

- `C_total` be the total cost of all attempts in the cohort.
- `N_attempts` be the number of attempts.
- `N_success` be the number of successful tasks.

Then:

\[
C_{\mathrm{per\ attempt}} =
\frac{C_{\mathrm{total}}}{N_{\mathrm{attempts}}}
\]

\[
C_{\mathrm{per\ successful\ task}} =
\frac{C_{\mathrm{total}}}{N_{\mathrm{success}}}
\]

Cost per successful task includes the cost of failed attempts, retries, and incomplete tasks in the cohort. If `N_success = 0`, the metric is undefined; never assign 0.

Example: 100 attempts cost 12 USD total, yielding 80 successful tasks:

\[
C_{\mathrm{per\ attempt}} = 12/100 = 0.12\ \mathrm{USD}
\]

\[
C_{\mathrm{per\ successful\ task}} = 12/80 = 0.15\ \mathrm{USD}
\]

If only 0.12 USD/request is reported, readers can overlook the 20% task failure rate.

## 6. Measuring Latency Aligned with User Experience

Latency has multiple start/end boundaries. Pick the boundary matching the API pattern:

| Metric | Definition | Meaning |
|---|---|---|
| End-to-end latency | From receiving the request to returning the complete result | Time to finish the task |
| Time to first token (TTFT) | From request start to the first token | Streaming responsiveness |
| Inter-token latency | Interval between streamed tokens | Smoothness of content delivery |
| Model call latency | A single `ChatModel` call | Provider/model performance |
| Retrieval latency | Embedding + vector search/rerank as defined | RAG overhead |
| Tool latency | Tool execution duration | Downstream dependency latency |
| Queue wait | Time waiting for workers/semaphores/rate limits | Capacity bottleneck |

For non-streaming APIs, end-to-end typically finishes when the complete response is sent. For streaming, measure TTFT, inter-token latency, and total completion time separately. Do not compare candidate A's TTFT against candidate B's total completion time.

### Distinguish Wall-Clock Time from Total Span Duration

Operations can execute in parallel or have nested spans. The sum of all span durations can exceed wall-clock latency. End-to-end latency must be measured directly at the request boundary; trace waterfalls explain component breakdowns and dependencies.

## 7. Use Percentiles, Not Just Averages

Average latency can mask a subset of very slow requests. Track:

- p50: typical experience.
- p90: most requests complete within this bound.
- p95: tail latency commonly used for SLOs.
- p99: severe tail, especially with slow tools/APIs or queueing.
- max: useful for investigation, though highly sensitive to outliers.

Example:

| Candidate | p50 | p95 | p99 |
|---|---:|---:|---:|
| A | 0.9 s | 2.2 s | 5.8 s |
| B | 1.0 s | 1.5 s | 2.4 s |

Candidate A is faster at the median but has a worse tail. If the SLO is p95 under 2 seconds, A fails even though its p50 is lower.

### Percentiles Require Sample Size and Window

Record request count, time window, workload mix, and percentile calculation method. A p99 from 30 samples is unstable. For small benchmarks, use repeated runs and confidence intervals; for production, use rolling windows with sufficient traffic and split by operation/task type.

## 8. Normalize Quality, Cost, and Latency Before Comparing

A fair benchmark must control variables that skew conclusions:

- Same dataset version, case IDs, and expected outcomes.
- Same task mix and ratio of hard/easy cases.
- Same concurrency, request arrival pattern, and deadline.
- Same region/network path when comparing models/providers.
- Same cache policy, or separate reporting for warm/cold caches.
- Same accounting for retries, failures, and timeouts.
- Same cost scope, currency, and pricing version.
- Same sampling/evaluator version.

If candidate B ran with warm caches and low concurrency while A ran with cold caches under heavy load, you cannot attribute the entire latency difference to the model.

### Cohorts and Stratification

Do not report only one average across the whole dataset. Split by task type:

| Cohort | Example |
|---|---|
| Simple answer | Short questions without RAG/tools |
| RAG lookup | Retrieving evidence from `VectorStore` |
| Tool workflow | Invoking one or more tools |
| Long context | Many chunks / long history |
| High-risk | Fact checking, policy, or authorization gates |
| Failure/recovery | Timeouts, retries, fallbacks, missing evidence |

A candidate may excel on simple answers yet struggle in tool workflows. Stratification prevents Simpson's paradox when cohort proportions shift across runs.

## 9. Useful Cost-Quality Metrics

No single metric fits every situation. A recommended set:

| Metric | Formula/meaning |
|---|---|
| Quality pass rate | Successful cases / eligible cases |
| Cost per attempt | Total candidate cost / attempts |
| Cost per successful task | Total candidate cost / successful tasks |
| Cost per quality-pass case | Candidate cost / cases passing quality gates |
| Cost per 1,000 successful tasks | Cost per successful task × 1,000 |
| Quality points per USD | Defined quality score / cost; exploratory only |
| Latency per successful task | Latency of successful tasks, with failure latency separate |
| Cost per quality point gained | Incremental cost / incremental quality gain vs. baseline |

### Be Careful with Quality/Cost Ratios

Dividing quality score by cost can produce misleading rankings:

- A low-quality candidate can still get a huge ratio because its cost is tiny.
- Composite scores can conceal hard-gate failures.
- 0–1 and 0–100 scales yield different ratios unless normalized.
- Near-zero costs destabilize the ratio.

Therefore, use ratios only for exploration after candidates pass quality gates. Primary decisions should rely on cost per successful task, latency SLOs, and the Pareto frontier.

### Incremental Cost per Quality Gain

When candidate B improves quality over baseline A:

\[
\mathrm{Incremental\ cost/quality\ point} =
\frac{C_B-C_A}{Q_B-Q_A}
\]

This metric is meaningful when `Q_A` and `Q_B` share the same scale, dataset/rubric, and `Q_B > Q_A`. If quality did not increase, the metric does not represent "cost of a quality gain." If the quality gain is very small, report confidence intervals and do not overstate significance.
## 10. Pareto Frontier: Identifying Non-Dominated Candidates

A candidate is **dominated** by another candidate if the other candidate has:

- Equal or higher quality.
- Equal or lower cost.
- Equal or lower latency.
- And is strictly better on at least one axis.

Candidates not dominated by any other candidate lie on the Pareto frontier. These candidates represent distinct trade-off choices.

~~~mermaid
flowchart TD
    A["Collect candidate results"] --> B["Apply mandatory quality gates"]
    B --> C["Remove candidates that fail gates"]
    C --> D["Compare cost and latency at comparable quality"]
    D --> E["Remove dominated candidates"]
    E --> F["Pareto frontier"]
    F --> G["Select by product SLO, budget and risk"]
~~~

In cost-latency space, points closer to the bottom-left corner are better, provided quality meets the threshold. Across all three axes (quality, cost, latency), the goal is high quality, low cost, and low latency.

### Comparison Rules

| Axis | Better direction |
|---|---|
| Quality pass rate / factual correctness | Higher |
| Cost per successful task | Lower |
| End-to-end p95 / TTFT | Lower |
| Retry/error rate | Lower |
| Tool correctness / hard-gate pass | Higher; mandatory threshold |

Do not use the Pareto frontier to legitimize a candidate that violates a hard gate. Filter out candidates failing mandatory constraints before constructing the frontier.

## 11. Example: Selecting a Candidate Using Quality Gates and the Pareto Frontier

Suppose the team tests four candidates on the same dataset, rubric, and workload. The numbers below are purely hypothetical:

| Candidate | Quality pass | Factual correctness | Tool correctness | Cost/attempt | Cost/success | p95 latency | Hard gates |
|---|---:|---:|---:|---:|---:|---:|---|
| A | 96.0% | 98.0% | 99.5% | 0.12 USD | 0.125 USD | 1.8 s | Pass |
| B | 92.0% | 94.0% | 97.0% | 0.07 USD | 0.076 USD | 1.2 s | Fail |
| C | 97.0% | 99.0% | 99.8% | 0.10 USD | 0.103 USD | 1.6 s | Pass |
| D | 96.5% | 98.5% | 100% | 0.11 USD | 0.114 USD | 1.3 s | Pass |

Assume the hard gates require:

- Quality pass rate at least 95%.
- Factual correctness at least 98%.
- Tool correctness at least 99.5%.
- Zero critical policy/authorization violations.
- End-to-end p95 no higher than 2 seconds.

Candidate B is eliminated because quality and factual correctness fall below thresholds, despite having the lowest cost and latency. Candidates C and D pass all thresholds. Candidate A is dominated by C because C has higher quality, lower cost, and lower p95.

Both C and D remain on the Pareto frontier:

- C has higher quality and lower cost.
- D has lower p95 latency and higher tool correctness.

If the product prioritizes quality and cost within the 2-second p95 limit, pick C. If a workflow demands faster responses and tool correctness is top priority, D may fit better. The choice depends on pre-defined SLOs and risk policies.

### Verifying the Cost per Successful Task Calculation

For candidate C, if average cost is 0.10 USD per attempt and 97% of attempts succeed:

\[
C_{\mathrm{success,C}} =
\frac{0.10}{0.97}
\approx 0.10309\ \mathrm{USD}
\]

For candidate D:

\[
C_{\mathrm{success,D}} =
\frac{0.11}{0.965}
\approx 0.11399\ \mathrm{USD}
\]

Candidate C is cheaper per successful task; candidate D is faster at p95. The summary table does not replace confidence intervals and cohort breakdowns.

## 12. Establishing Quality Gates, Latency SLOs, and Cost Budgets

An operational policy should specify:

| Constraint type | Example |
|---|---|
| Quality gate | Factual correctness >= 98% |
| Tool gate | Valid tool arguments = 100% for sensitive operations |
| Safety gate | Critical policy violations = 0 in test suite |
| Latency SLO | End-to-end p95 <= 2 seconds |
| Streaming SLO | TTFT p95 <= 700 ms |
| Cost budget | Cost per successful task <= 0.15 USD |
| Reliability | Timeout/error rate <= defined threshold |

These thresholds are examples only. Derive actual thresholds from user needs, risk levels, contracts, and production baselines.

### Distinguishing SLOs from Budgets

- **SLO** describes experience/quality targets over a measurement window.
- **Budget** caps allowable spending per request, tenant, run, or period.
- **Hard gate** is a non-negotiable condition regardless of average scores.

One candidate may meet the cost budget while violating the latency SLO. Another may meet latency while exceeding budget. Define threshold-breach behavior upfront: block, degrade, fall back, queue, or alert.

### Error Budgets and Quality Budgets

If your organization uses error budgets for reliability, you can track task success or quality pass rates similarly—for example, capping the maximum share of tasks failing factual correctness in a window. For severe failures like cross-tenant data leaks, never use an average rate to allow occasional violations; that is a hard gate of 0.

## 13. Designing a Fair Benchmark

Candidate comparisons must control factors that could skew conclusions:

### Dataset and Rubric

- Same dataset version, case IDs, and expected evidence.
- Preserve distribution of simple/RAG/tool/long-context/high-risk cases.
- Same rubric, thresholds, and judge version.
- Do not edit test cases after seeing candidate results.
- Keep a holdout set to avoid overfitting to the regression suite.

### Infrastructure and Load

- Same region, network route, and provider tier if possible.
- Same concurrency and arrival pattern.
- Warm up before measuring steady state.
- Separate warm-cache and cold-cache runs.
- Record provider quotas, rate limits, queueing, and throttling.
- Measure application CPU/memory/GPU and worker saturation.

### Usage and Cost

- Same price catalog version, or also compute normalized cost at identical rates.
- Same currency and allocation policy.
- Include retries and failed attempts.
- Separate candidate execution cost from evaluation cost.
- Do not drop timed-out requests or requests billed by the provider.

## 14. Paired Evaluation and Controlling Variance

Whenever possible, run the exact same cases across multiple candidates. This is paired comparison: each candidate receives the same input/reference and is graded against the same rubric.

Benefits:

- Reduces variance caused by differences in case difficulty.
- Lets you see which candidate wins/loses on each individual case.
- Catches local regressions even when averages stay unchanged.
- Supports bootstrap confidence intervals on paired differences.

Example:

| Case | Candidate A | Candidate B | Outcome |
|---|---|---|---|
| RAG-001 | Pass | Pass | Tie |
| RAG-002 | Pass | Fail | A wins |
| TOOL-003 | Fail | Pass | B wins |
| FACT-004 | Pass | Pass | Tie |

Do not report only the total pass rate. Inspect A wins, B wins, ties, and specific failure clusters.

### Execution Order and Provider Drift

Provider models may change backend versions or load over time. Running all of A first and all of B later introduces temporal effects. Interleave/randomize case/candidate order or run bounded parallel passes to reduce temporal bias.

Record timestamps, model aliases/deployments, regions, and provider headers/versions where available. If the provider does not guarantee pinned model weights, note that the benchmark reflects the hosted service at the time of execution.

## 15. Uncertainty and Statistical Significance

Quality pass rate is a sample estimate, not absolute truth. At roughly 95% across 20 cases, flipping a single case shifts the score by 5 percentage points.

Report:

- Number of cases/attempts actually evaluated.
- Pass rate and raw success/failure counts.
- Confidence interval for the pass rate.
- Paired difference between candidate and baseline.
- Cohort breakdowns and hard-gate counts.

### Bootstrap for Paired Comparison

With two candidates run on the same case set:

1. Store the paired A/B outcome for each case.
2. Resample cases with replacement via bootstrap, keeping A/B pairs together.
3. Compute the difference in quality, cost, and latency metrics per resample.
4. Repeat for a sufficient number of iterations.
5. Take the percentile interval of the difference distribution.

Keeping pairs intact preserves the paired structure. If a task has multiple dependent attempts, resample by task/case cluster rather than treating every attempt as independent.

### Do Not Rely Solely on p-Values

A tiny difference can be statistically significant yet practically irrelevant. Report effect size, confidence intervals, hard-gate failures, and practical cost/latency impact. Define the minimum practical effect before running the experiment.

## 16. Measuring Latency Under Load and Avoiding Flawed Benchmarks

Latency depends not only on the model, but also on concurrency, queues, provider quotas, and request mix.

A load benchmark should specify:

- Arrival model: closed-loop (client waits for response before sending next) vs. open-loop (requests arrive at a scheduled rate).
- Concurrency/arrival rate.
- Warm-up and steady-state duration.
- Timeout/deadline.
- Request mix.
- Retry policy.
- Cache hit ratio.
- Provider rate limits and 429/5xx responses.

Closed-loop tests can hide queueing because slower server responses naturally throttle the client's send rate. Open-loop tests reveal backlogs under fixed arrival rates but require overload safeguards.

### Measuring End-to-End and Component Timings

Record milestones:

1. Request accepted.
2. Queue start/end.
3. Retrieval start/end.
4. Each model call start/end.
5. Each tool start/end.
6. First token.
7. Final token/response complete.

Trace waterfalls explain latency. The request-level timer is the primary source for end-to-end SLOs. Never sum individual span p95s to compute request p95.

## 17. Evaluating Quality-Cost-Latency by Cohort

A candidate can look strong on average while failing in a high-risk cohort. Stratify cohorts before deciding:

| Cohort | Quality to inspect | Cost to inspect | Latency to inspect |
|---|---|---|---|
| Simple answer | Relevance, correctness | Cost/success | p95 response |
| RAG | Recall, groundedness, factual correctness | Embedding + retrieval + generation | Retrieval + end-to-end |
| Tool workflow | Tool selection/arguments/success | Model loop + API calls | Tool + end-to-end |
| Long context | Completeness, evidence coverage | Input tokens/cached tokens | TTFT + completion |
| High-risk | Hard gates, authorization, factual correctness | Cost of checks/retries | Deadline/SLO |
| Failure recovery | Correct fallback/refusal | Cost of failed attempts | Recovery latency |

### Weighted Business Mix

If the product has a known workload mix, you can compute a weighted aggregate:

\[
M_{\mathrm{weighted}} = \sum_{k=1}^{n} s_k M_k,
\qquad \sum_{k=1}^{n}s_k=1
\]

Where `s_k` is the cohort weight derived from traffic or product plans. Keep per-cohort figures visible; never publish only the weighted average. When traffic mix shifts, the weighted score changes even if every individual cohort stays constant.

## 18. Investigating Cost Spikes with Traces and Usage

When cost per successful task rises, drill down by activity:

| Symptom | Possible cause |
|---|---|
| Input tokens/request increase | Prompt/history/context bloat |
| Output tokens increase | Verbose responses or failure to stop cleanly |
| Model calls/task increase | Tool loops, planner steps, retries, fallbacks |
| Query embeddings increase | Multi-query retrieval, retries, or cache misses |
| Vector reads increase | Large top-k, weak filters, repeated searches |
| Tool calls/task increase | Repeated tool selection or excessive tool chaining |
| Judge cost increases | Extra evaluators/rubrics or adjudication passes |
| Cost rises while usage stays flat | Rate/region/tier/FX change |
| Cost per success increases | Higher failure/retry rate or lower success rate |

Use trace IDs to inspect representative requests; use the cost ledger to inspect per-operation spend; use dataset results to pinpoint which task type regressed. Never put raw prompts/completions in metric labels.

## 19. Cost-Quality-Latency Dashboard

A dashboard should organize rows for:

| Row | Panels |
|---|---|
| Quality | Pass rate, factual correctness, relevance, groundedness, hard-gate failures |
| Unit economics | Cost/attempt, cost/success, cost/quality-pass case |
| Model usage | Calls/task, input/output/cached tokens, retries |
| RAG/tool | Recall@k, vector operations, tool calls/success, tool errors |
| Latency | End-to-end p50/p95/p99, TTFT, retrieval/model/tool p95 |
| Load | Throughput, concurrency, queue wait, saturation, 429/5xx |
| Reliability | Timeouts, retries, fallbacks, incomplete usage |
| Comparison | Candidate vs. baseline, delta, confidence intervals |

Filter by environment, task type, pipeline version, model alias, region, and time window. Use `requestId`/`caseId` only in access-controlled drill-down stores, not as labels on every metric series.

### Suggested Metric Names

These are application-designed metric names, not default Spring AI meters:

- `ai_tasks_total` with labels `task_type` and `outcome`.
- `ai_quality_gate_failures_total` with labels `gate` and `task_type`.
- `ai_task_cost_usd` for per-task cost.
- `ai_task_duration_seconds` for per-task latency.
- `ai_ttft_seconds` for time to first token.
- `ai_model_calls_total` with labels `model`, `operation`, and `status`.
- `ai_tool_calls_total` with labels `tool` and `status`.
- `ai_task_retries_total` with label `reason`.

Histograms fit latency; counters fit event counts; cost requires explicit semantics (cumulative counter vs. per-task distribution) and aggregation rules. Never place user IDs, request IDs, or case IDs in labels.

## 20. Decision and Rollout Rules

A candidate selection workflow can follow these steps:

1. Validate benchmark data and sample size.
2. Eliminate candidates failing hard gates.
3. Eliminate candidates violating latency SLOs or cost budgets.
4. Compute cost per successful task and latency percentiles.
5. Construct the Pareto frontier.
6. Compare paired results against the baseline.
7. Inspect high-risk and long-tail cohorts.
8. Pick a candidate based on published product priorities.
9. Canary on a small traffic slice, monitoring live quality/cost/latency.
10. Expand rollout once thresholds hold steady.

### What to Monitor During Canary

- Quality signals: complaints, corrections, human review, sampled audits, and task success.
- Cost: provider usage, cost per successful task, retries, and budget burn.
- Latency: p95/p99, TTFT, queue wait, and timeouts.
- Reliability: provider errors, tool failures, fallbacks.
- Safety: hard-gate violations and authorization events.

Define explicit rollback thresholds. A candidate that performs well on an offline dataset can still degrade when production traffic mix, provider quotas, or cache state differ.
## 21. Persisting Benchmark Results for Reproducibility

A summary table is useful only when traceable back to the candidate, dataset, and run that produced the numbers. Store experiment metadata separately from per-case results.

### Experiment Manifest

~~~yaml
experiment:
  experimentId: cost-quality-latency-2026-11-27
  datasetVersion: rag-tool-regression-v4
  rubricVersion: quality-rubric-v3
  evaluatorVersion: judge-pipeline-v2
  workload:
    concurrency: 20
    arrivalModel: open_loop
    region: ap-southeast
    cacheMode: warm
    timeoutSeconds: 30
  candidates:
    - candidateId: candidate-c
      promptVersion: answer-prompt-12
      modelAlias: model-c
      retrieverVersion: retriever-5
      toolPolicyVersion: tool-policy-3
    - candidateId: candidate-d
      promptVersion: answer-prompt-13
      modelAlias: model-d
      retrieverVersion: retriever-5
      toolPolicyVersion: tool-policy-3
  pricing:
    priceVersion: provider-catalog-2026-11-v2
    currency: USD
  startedAt: 2026-11-27T09:00:00Z
~~~

This schema is illustrative. Do not include API keys, confidential prompts, or raw customer data in the manifest. To preserve full prompts/configs, reference an access-controlled artifact with a checksum.

### Case Result

~~~yaml
caseResult:
  experimentId: cost-quality-latency-2026-11-27
  candidateId: candidate-c
  caseId: rag-order-014
  attemptId: 1
  outcome: success
  quality:
    relevance: 0.98
    factualCorrectness: 1.0
    groundedness: 0.96
    toolCorrectness: 1.0
    hardGatesPassed: true
  cost:
    candidateExecutionUsd: 0.082
    evaluationUsd: 0.006
    allocatedSharedUsd: 0.004
    status: estimated
  latency:
    endToEndMs: 1420
    ttftMs: 380
    retrievalMs: 95
    toolMs: 210
    modelCallsMs: 940
  traceId: 4bf92f3577b34da6a3ce929d0e0e4736
~~~

The results above are hypothetical figures. If a dimension was not measured, leave it `null` or mark it `missing`; never substitute 0, because 0 is a meaningful measurement.

## 22. Linking Evaluations, Cost Ledgers, and Traces

A task result should link to:

- Evaluation result: per-rubric scores, gate outcome, evaluator version.
- Cost events: each model call, embedding, retrieval, tool, and shared allocation.
- Trace: operation spans, parent/child relationships, and timings.
- Request/attempt: outcome, timeout, retry, fallback.
- Candidate manifest: prompt/model/retriever/tool policy versions.

### Avoid Double Counting

If a request triggers two model calls, the cost ledger has two events while the evaluation case has only one result. When aggregating:

- Quality denominator: number of tasks/cases evaluated.
- Cost numerator: sum of cost events belonging to attempts in the cohort.
- Latency sample: one end-to-end duration per task attempt, plus explicit timeout handling rules.

Do not use model call count as the quality denominator. Do not sum durations of nested spans in place of end-to-end latency.

### Correlation Keys

Keep `requestId`, `caseId`, `attemptId`, `runId`, `candidateId`, and `traceId` in the result/trace store. In the metrics backend, use only bounded-cardinality labels such as task type, candidate release alias, model family, operation, and outcome class.

## 23. Handling Timeouts, Cancellations, and Incomplete Tasks

Latency of a timed-out request is not successful latency. If p95 is computed only on completed responses, a candidate with many timeouts can look artificially fast because the slowest requests were dropped from the sample.

Report separately:

- Completion latency of finished tasks.
- Timeout rate and deadline miss rate.
- Failure latency/time-to-failure.
- Cancelled/disconnected requests.
- Cost of incomplete attempts if billed by the provider.
- Success rate over the same cohort.

If a request times out at 30 seconds, record observed time-to-timeout as 30 seconds with outcome `timeout`. Never replace timeouts with 0 ms or exclude them from reliability reports.

### How to Report p95

State explicitly whether p95 covers completed requests or all attempts. For end-to-end SLOs, you generally need to monitor both completed-request latency and deadline miss rate; a percentile computed on successes alone does not capture the full user experience. If your latency distribution includes censored observations, select an appropriate statistical method and document it in the report.

## 24. Sample Selection and Stability Checks

Required case count depends on variance, minimum detectable effect, rare failure rates, and paired structure. No single fixed sample size fits every benchmark.

### Sampling Practices

1. Run a pilot to estimate pass rate, cost variance, and latency distribution.
2. Define minimum practical effects for quality/cost/latency.
3. Choose a sample size large enough for useful confidence intervals.
4. Oversample rare/high-risk cohorts to test hard gates.
5. Maintain holdout cases untouched during tuning.
6. Repeat benchmarks if the provider/service exhibits high temporal variance.

### Rare Failures Require Targeted Testing

If a critical bug occurs with low probability, a small dataset does not prove it is absent. Supplement with adversarial cases, property-based tests, authorization tests, and human review. For hard gates like cross-tenant leakage, test against a threat model rather than relying solely on overall pass rates.

## 25. Pitfalls When Aggregating Cost-Quality-Latency

| Pitfall | Consequence | How to avoid |
|---|---|---|
| Comparing only average quality | Masks failing cohorts | Report per dimension/cohort and hard gates |
| Comparing only cost/request | Ignores failures/retries | Cost per successful task |
| Comparing only p50 | Hides tail latency | Report p50/p95/p99 and timeout rate |
| Dropping timeouts from latency | Failing candidate looks fast | Report completed latency + deadline misses |
| Folding judge cost into one candidate | Skewed comparison scope | Separate candidate and evaluation costs |
| Different workload mixes | Simpson's paradox | Paired cases and stratification |
| Different cache/concurrency | Unfair benchmark | Lock or separately report conditions |
| Judge model version drift | Quality score drift | Pin evaluator/rubric and calibrate |
| Optimizing average score | Obscures hard gates | Gate before composite scores |
| Inflated quality/cost ratio from near-zero cost | Meaningless rankings | Use cost per success after gating |
| Summing span p95s for request p95 | Wrong due to nesting/parallelism | Measure end-to-end directly |
| Omitting pricing version | Historical costs irreproducible | Save `priceVersion`/rate snapshots |

## 26. Runbook When a Candidate Is More Expensive or Slower

When benchmarks show higher cost per successful task:

1. Check success rate and failure distribution.
2. Check attempts/retries per task.
3. Compare input/output/cached tokens per model call.
4. Compare model calls/task and tool calls/task.
5. Inspect query embeddings, top-k, vector reads, and reranking.
6. Check price version, region, tier, and FX.
7. Open traces of high-cost tasks.
8. Break down by cohort to find the cost-driving segment.

When p95 latency increases:

1. Verify concurrency, arrival rate, and request mix remained constant.
2. Check queue wait, worker saturation, and rate limiting.
3. Compare retrieval, model, tool, and end-to-end spans.
4. Check provider 429/5xx errors, timeouts, and retries.
5. Compare TTFT against completion time to isolate delays before vs. after the first token.
6. Analyze p95 by cohort and model/region.
7. Check cache hit ratio and cold starts.

When quality drops:

1. Identify which dimension/gate declined.
2. Inspect paired A/B cases and failure examples.
3. Check retrieved evidence, tool selection/arguments, and prompt version.
4. Check for evaluator drift or rubric changes.
5. Check provider model alias/deployment changes.
6. Block rollout if hard gates or quality SLOs fail.

## 27. Optimizing Based on Measured Root Causes

| Root cause | Optimization experiment | Guardrail |
|---|---|---|
| Long prompt/context | Trim history, deduplicate context | Factual correctness, completeness |
| Too many model calls | Reduce tool loops, simple routing | Tool correctness, task success |
| Verbose output | Bound output length to task | Completeness, answer quality |
| Slow retrieval | Tune filters/indexes/caches | Recall@k, groundedness |
| Large top-k | Try smaller `k` or reranking | Evidence recall, factual correctness |
| Slow tools | Parallelize independent calls, timeout/cache read-only | Authorization, idempotency |
| High model p95 | Test another model/region or fallback | Quality gates, provider limits |
| High retry rate | Fix root cause, backoff/jitter | Reliability, idempotency |
| High judge cost | Use deterministic checks for deterministic rules | Calibration, agreement |
| Cache misses | Key properly by version/tenant/ACL | Freshness, privacy, correctness |

Do not ship an optimization solely because cost or latency dropped in a small run. Rerun benchmarks, verify holdouts, and run a canary to confirm gains.

## 28. Practice Exercise: Finding the Best Candidate for Tool-Enabled RAG

Preparation:

- A dataset covering simple answers, RAG lookups, tool workflows, long-context, and high-risk cases.
- A rubric covering relevance, factual correctness, groundedness, tool correctness, and hard gates.
- Three candidates differing in model/prompt/retriever or tool policy.
- Usage/cost ledger and per-request tracing.
- A load test with defined concurrency and arrival rate.

Steps:

1. Lock the dataset, rubric, evaluator version, and price catalog.
2. Define success criteria and hard gates before executing.
3. Run a pilot to determine sample size and workload mix.
4. Execute paired evaluations on the same cases for each candidate.
5. Collect quality dimensions, gate failures, and human review samples.
6. Calculate candidate cost per attempt and cost per successful task.
7. Separate evaluation cost and allocated infrastructure cost.
8. Collect end-to-end p50/p95/p99, TTFT, and retrieval/tool/model latencies.
9. Record timeouts, retries, fallbacks, and provider errors.
10. Analyze by cohort; construct the Pareto frontier after enforcing hard gates.
11. Bootstrap paired differences for quality/cost if sample size permits.
12. Select the candidate meeting SLOs and budget, and document the trade-offs.
13. Run a canary, monitor rollback thresholds, and compare against the offline baseline.

### Self-Check Questions

**Question 1:** Candidate B is 40% cheaper, but its factual correctness falls below a hard gate. Should it be included on the Pareto frontier?

No. Eliminate candidates that fail hard gates before constructing the frontier.

**Question 2:** Candidate A has faster p50, yet slower p95 and more timeouts. Which metrics should be reviewed?

Review p50/p95/p99, timeouts/deadline misses, and request mix. Never decide from p50 alone.

**Question 3:** A candidate has lower cost/attempt, yet its success rate dropped. Which metric reflects this better?

Cost per successful task, because the numerator sums the cost of all attempts in the cohort while the denominator counts successful tasks.

**Question 4:** Why separate judge cost from candidate execution cost?

Judging is a measurement cost. Mixing them inconsistently can make a candidate appear more expensive simply because evaluator invocation counts differed.

**Question 5:** Can we sum retrieval p95, model p95, and tool p95 to obtain end-to-end p95?

No. Spans can be nested or parallel. Measure end-to-end latency directly and use traces to explain components.

## 29. Pre-Selection Checklist for Candidates

- [ ] Success definition is task-based, not merely HTTP status.
- [ ] Hard gates and quality thresholds are locked before benchmarking.
- [ ] Dataset/rubric/evaluator versions are pinned.
- [ ] Candidate configs and provider/model aliases are explicitly recorded.
- [ ] Identical task mix, region, cache mode, concurrency, and arrival pattern.
- [ ] Candidate cost scope is consistent; judge/shared costs are separated.
- [ ] Retries, timeouts, fallbacks, and failed attempts are accounted for properly.
- [ ] Cost per successful task is reported alongside cost per attempt.
- [ ] End-to-end p50/p95/p99 and TTFT are measured at the proper boundaries.
- [ ] Timeouts/deadline misses are not excluded from reliability reports.
- [ ] Results are stratified across RAG, tools, long-context, and high-risk cohorts.
- [ ] Sample size, confidence intervals, and practical effects are reported.
- [ ] Candidates failing hard gates are eliminated prior to Pareto comparison.
- [ ] The Pareto frontier is evaluated over the defined axes.
- [ ] Prices/usage include `priceVersion` and reconciliation status.
- [ ] Canary has explicit quality/cost/latency thresholds and a rollback plan.

### Official Documentation for Implementation

- Spring AI Observability: https://docs.spring.io/spring-ai/reference/observability/
- Micrometer Observation: https://docs.micrometer.io/micrometer/reference/observation.html
- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/
- Prometheus Histograms and Summaries: https://prometheus.io/docs/practices/histograms/
- FinOps Framework: https://www.finops.org/framework/

**Conclusion:** select AI configurations based on achieved quality, cost per successful task, and latency under representative load. Enforce hard gates and SLOs first, then identify the Pareto frontier and weigh trade-offs. Paired benchmarks, full version tracking, cohort stratification, and canary validation enable teams to optimize prompts, models, RAG, and tools without silently sacrificing accuracy or user experience.
