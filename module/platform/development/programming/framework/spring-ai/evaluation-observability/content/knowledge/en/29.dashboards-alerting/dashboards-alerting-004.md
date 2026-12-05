# Monitoring Pass Rates, Judge Errors, and Unevaluated Cases

## 1. Why Pass Rate Alone Is Not Enough

An evaluation run contains 1,000 cases. The dashboard reports a factuality pass rate of 98%. That sounds great, yet if only 250 cases were scored, 500 cases were skipped, 150 cases hit judge errors, and 100 cases are still pending, the 98% headline is deeply misleading.

Pass rate only describes cases that received a valid evaluation outcome. It does not tell you:

- How many cases were eligible to enter evaluation?
- How many cases were actually selected for scoring?
- How many cases finished as pass or fail?
- How many judge calls hit timeouts, rate limits, or errors?
- How many judge responses failed to parse?
- How many cases were skipped, not applicable, or still pending?
- Whether the score is trustworthy when sample sizes are small or the judge changed?

For Spring AI applications, you need to monitor **answer quality**, **evaluator/judge health**, and **evaluation coverage** simultaneously. A broken judge service can leave dashboards blank, which says nothing about whether the generator is performing well or poorly.

This lesson belongs to the **Dashboards and Alerting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality with datasets, relevance and fact-checking criteria, and testing RAG/tool calling flows; while measuring metrics, traces, cost, and latency to trace degradations across prompt, model, and pipeline versions.

After this lesson, you will be able to:

1. Design outcome states to distinguish pass, fail, error, skipped, and unevaluated cases.
2. Define accurate denominators for pass rate, judge error rate, and evaluation coverage.
3. Track technical errors, invalid responses, and judge retries.
4. Detect pending backlogs and groups of cases frequently skipped.
5. Assess judge reliability using a human-labeled dataset.
6. Write PromQL queries and alerts for quality regressions, evaluator outages, and low coverage.
7. Trace from dashboards down to evaluation runs, traces, cases, and prompt/model/rubric versions.

## 2. Separating Three Questions: Quality, Judge Health, and Coverage

Three metric groups should be displayed separately:

| Group | Question | Example Metrics |
|---|---|---|
| Answer quality | Do scored answers meet the criteria? | Pass rate, score distribution, human agreement |
| Judge/evaluator health | Is the scoring pipeline operating properly? | Attempt error rate, invalid response rate, judge latency |
| Evaluation coverage | Out of expected cases, how many received valid results? | Selection rate, completion coverage, skipped/pending count |

Examples:

- Factuality pass rate drops from 96% to 88% while judge error rate remains low: likely a genuine quality regression.
- Pass rate stays at 96% while judge error rate jumps to 40%: the pass rate reflects only a fraction of the workload.
- The judge is healthy and pass rate is high, yet coverage is only 15%: the evaluation suite may be missing most cases.
- Coverage is high, yet judge-human agreement drops: the evaluator is technically healthy, but its judgment may have drifted.

Do not merge these three groups into one aggregate score. Each group needs its own panels, denominators, and remediation actions.

## 3. State Model for an Evaluation Case

A case can move through several states. Clearly define its terminal outcome:

| Outcome | Meaning | Included in Pass Rate? |
|---|---|---|
| PASS | Judge returns a valid result and case passes criterion | Yes, numerator and denominator |
| FAIL | Judge returns a valid result and case fails criterion | Yes, denominator only |
| ERROR | Evaluation could not complete due to technical error after retry policy | No |
| INVALID | Judge returned out-of-schema or unparseable output | No |
| SKIPPED | Case was selected but intentionally skipped by policy | No |
| NOT_APPLICABLE | Criterion does not apply to this case | No |
| INCONCLUSIVE | Evaluated, but evidence is insufficient to decide | No |
| PENDING | Waiting to be processed or waiting for judge completion | Not a terminal outcome |

`PASS` and `FAIL` are quality outcomes. `ERROR` and `INVALID` reflect the evaluation pipeline. `SKIPPED` and `NOT_APPLICABLE` reflect scope decisions. `PENDING` reflects unfinished work.

Never convert `ERROR` into `FAIL`. If the judge timed out, the system does not know whether the answer was right or wrong. Similarly, never convert `SKIPPED` into `PASS`, because there is no evaluation evidence.

`PENDING` is a transient state; once a deadline expires, the system must transition it to retry, `ERROR`, or another well-defined terminal state. Never leave cases pending indefinitely.

## 4. Separating Case Outcomes from Judge Attempts

One case can trigger multiple judge calls due to retries. Store two levels of data:

- **Case outcome:** the final result of the criterion on the case after the retry policy finishes.
- **Judge attempt:** each individual invocation of the evaluator/judge model, including failed ones.

Example:

~~~text
Case RAG-042 / factuality
  Attempt 1: timeout
  Attempt 2: HTTP 429
  Attempt 3: valid judgment -> FAIL

Terminal case outcome: FAIL
Attempt error count: 2
Attempt total: 3
~~~

This case contributes only one `FAIL` to pass rate. The two failed attempts count toward judge attempt error rate. Adding all three attempts into the case denominator would distort both pass rate and coverage.

A case can also end in `ERROR` after exhausting retries. In that case there is no pass/fail outcome, yet the terminal case error must still be recorded.

Store `attempt ID`, `case ID`, `evaluation run ID`, and `trace ID` in the evaluation store. Do not place individual IDs into Prometheus labels.

## 5. Defining Eligible, Selected, Applicable, and Evaluated

To keep denominators meaningful, distinguish these sets of cases:

1. **Eligible:** cases within the allowed evaluation scope by dataset, consent, route, and policy.
2. **Selected:** cases picked by the sampling policy or included in the run.
3. **Applicable:** cases where the criterion actually applies among the selected cases.
4. **Evaluated:** cases where the judge completed with a valid `PASS` or `FAIL` outcome.

Example for a 1,000-case dataset:

| Step | Count | Interpretation |
|---|---:|---|
| Eligible | 1,000 | Within evaluation scope |
| Selected | 800 | Sampling policy selected 80% |
| Applicable | 760 | 40 cases did not apply to this criterion |
| Evaluated | 700 | `PASS` + `FAIL` |
| ERROR/INVALID | 30 | Judge did not return a valid result |
| SKIPPED | 20 | Missing context or skipped by policy |
| PENDING | 10 | Not yet finished |

Numbers are illustrative. They must reconcile within the same cohort and evaluation run.

From this:

- Selection rate = selected / eligible = 80%.
- Applicability rate = applicable / selected = 95%.
- Completion coverage = evaluated / applicable = 700 / 760 = 92.1%.
- 60 applicable cases still lack a pass/fail result: 30 error/invalid, 20 skipped, and 10 pending.

`NOT_APPLICABLE` should be reported separately, not treated as an evaluator failure. If cases are filtered out prior to sampling due to policy, record the excluded count and reason so viewers understand the scope.

## 6. Pass Rate Formula with the Right Denominator

Pass rate is calculated strictly over validly evaluated cases:

\[
PassRate =
\frac{PASS}
{PASS + FAIL}
\]

Example with 665 `PASS` and 35 `FAIL`:

\[
PassRate = \frac{665}{665 + 35} = 95\%
\]

The 30 `ERROR`, 20 `SKIPPED`, and 10 `PENDING` cases are not added to the pass rate denominator. However, they must be shown alongside pass rate and reflected in coverage and status panels.

Do not compute:

\[
\frac{PASS}{Eligible}
\]

and call it pass rate. That formula mixes quality with sampling, evaluator health, and coverage. It can be named *successful assessment yield on eligible cases* if desired as a product metric, but must not replace pass rate.

Always display sample counts next to percentages, e.g., `665/700 PASS (95%)`. A bare 95% without numerator/denominator is hard to interpret.

## 7. Calculating Attempt-Level Evaluator Error Rate

Define an attempt as a single call to the evaluator/judge with a technical result:

- `COMPLETED`: judge returned an interpretable result.
- `ERROR`: timeout, provider 429/5xx, network error, or exception.
- `INVALID`: output missing fields, invalid schema, parse failure, or contract violation.

Attempt error rate:

\[
AttemptErrorRate =
\frac{ERROR + INVALID}
{COMPLETED + ERROR + INVALID}
\]

A `COMPLETED` attempt can yield `PASS`, `FAIL`, or `INCONCLUSIVE`; all three remain technically completed attempts. `INCONCLUSIVE` is not a transport error, though it does not contribute to pass rate.

Provide dedicated panels for:
- Transport/provider error rate.
- Invalid judge response rate.
- Evaluator application error rate.
- Inconclusive judgment rate.

A judge may return valid JSON stating there is insufficient evidence to decide. That is `INCONCLUSIVE`, not necessarily a technical failure.

## 8. Calculating Terminal Case Error Rate

Attempt error rate and terminal case error rate answer different questions.

- Attempt error rate shows whether individual judge calls are stable.
- Terminal case error rate shows how many cases remained unevaluable after the retry policy ran.

\[
TerminalCaseErrorRate =
\frac{Cases_{ERROR} + Cases_{INVALID}}
{Cases_{PASS} + Cases_{FAIL} + Cases_{ERROR} + Cases_{INVALID} + Cases_{INCONCLUSIVE}}
\]

The denominator includes cases with a terminal judgment or terminal technical outcome; `SKIPPED`, `NOT_APPLICABLE`, and `PENDING` are tracked separately. If a retry succeeds, a case can finish as `PASS` or `FAIL` despite earlier failed attempts. Thus, terminal case error rate can be lower than attempt error rate.

Track both so you know whether retries are rescuing the workload or merely masking an unstable judge service.

## 9. Evaluation Coverage and Unevaluated Cases

Coverage measures evaluation completion across cases truly in scope.

\[
CompletionCoverage =
\frac{PASS + FAIL}
{ApplicableSelectedCases}
\]

Beyond overall coverage, track unevaluated states:

| State | Common Causes |
|---|---|
| ERROR | Provider timeouts, quotas, evaluator crashes |
| INVALID | Unparseable judge output or missing verdict |
| SKIPPED | Budget limits, sampling rules, missing context |
| PENDING | Queue backlog, workers not caught up |
| INCONCLUSIVE | Insufficient evidence or uncertain judge |
| NOT_APPLICABLE | Criterion does not fit the case |

Low coverage is not always a bug. For instance, a sampling policy choosing 10% of production traffic is intentional. Compare coverage against **target selection rate** and **target completion coverage**, rather than demanding every eligible case be scored.

## 10. Distinguishing Skipped, Excluded, and Not Applicable

These three states have distinct meanings:

- **Excluded:** case was outside evaluation scope from the start, e.g., consent disallowed or out-of-scope route.
- **Skipped:** case was selected, yet evaluation did not run due to policy or missing data.
- **Not applicable:** criterion has no meaning for the case, e.g., tool correctness on a question requiring no tools.

If you lump all three into a single `skipped` counter, you will not know whether the pipeline dropped cases by policy, missing data, or mismatched criteria.

You can store bounded reason codes:

~~~text
excluded_reason:
  consent_restricted
  route_out_of_scope
  unsupported_locale

skipped_reason:
  missing_context
  budget_limit
  duplicate_case
  sampling_cancelled

not_applicable_reason:
  no_tool_expected
  no_retrieval_expected
  citation_not_required
~~~

Reason codes must come from a managed catalog. Never put raw queries or user content into labels.

## 11. Classifying Judge Errors

Judge errors should be classified specifically enough to drive action:

| Error Class | Examples | Action |
|---|---|---|
| TIMEOUT | Judge did not respond before deadline | Check latency, timeouts, and queues |
| RATE_LIMITED | Provider returned 429 | Check quotas, concurrency, and backoff |
| PROVIDER_5XX | Provider returned server error | Check provider status and fallback |
| NETWORK | DNS, TLS, or connection reset | Check network/HTTP client |
| INVALID_OUTPUT | Output violated schema | Check prompt, model, and structured output |
| PARSE_ERROR | Could not parse verdict | Check output contract/parser |
| MISSING_EVIDENCE | Missing context or reference data | Check input dataset and retrieval |
| CONFIGURATION | Missing model, rubric, or credential config | Check deployment/configuration |
| INTERNAL | Bug in evaluator adapter or persistence | Open application traces/logs |

Do not use exception messages as metric labels. Messages can contain URLs, request IDs, or dynamic values that cause unbounded cardinality. Use bounded error classes; store exception details in logs/traces with appropriate access controls.

## 12. Retry Policy for Evaluators

Retries can improve completion coverage, but they also increase cost and hide judge instability.

Guidelines:

1. Retry only transient errors such as timeouts, 429s, 5xx, or connection resets.
2. Never retry a `FAIL` verdict as though it were a technical error.
3. Never retry infinitely; cap attempts and set a per-case deadline.
4. Use exponential backoff with jitter for provider throttling.
5. Preserve attempt history and error classes.
6. Use an idempotency key when enqueuing or persisting results.
7. Once retries are exhausted, record terminal `ERROR` rather than dropping the case from dashboards.
8. If the judge model/rubric changes between retries, start a new evaluation run/version or enforce an explicit policy; do not mix judge versions within a single comparison result.

Retries must not inflate case counts. One case with three attempts is still one case in coverage and pass rate.

## 13. Tracking Judge Latency and Queue Backlog

Evaluators typically call another model to score outputs. Monitor their latency and queues separately from the generator.

Useful metrics:

- Evaluation attempts per second.
- Judge P50/P95/P99 duration.
- Pending evaluation cases.
- Queue age of the oldest pending case or queue-age percentiles.
- Retry attempts per case.
- Worker concurrency and utilization.
- Timeout/429 rate.
- Cost per evaluated case.

If pending count climbs steadily while attempts/s stays flat, worker capacity may be lower than the incoming evaluation rate. If judge P95 climbs alongside 429s, reducing concurrency or increasing backoff may work better than adding more workers.

Do not run evaluation synchronously on the user request critical path until you have measured its latency and availability impact. Online evaluation usually fits asynchronous queues and controlled sampling better.

## 14. Measuring Judge Scores and Result Distributions

If an evaluator returns continuous scores, store them on a well-defined scale, such as 0 to 1. Do not mix 0–1 scores with 0–5 scores or ordinal rubrics without normalization.

Dashboards should include:

- Score histograms by criterion.
- `PASS`/`FAIL` by threshold version.
- `INCONCLUSIVE` rate.
- Score distributions by prompt/model version.
- Judge model and rubric version.
- Human agreement per criterion.

Do not show only average scores. Two releases can share a 0.85 mean with completely different distributions: one tightly clustered around 0.85, the other polarized with many very low and very high cases.

If scores convert to `PASS`/`FAIL` via a threshold, store the threshold version. Changing a threshold shifts pass rates even when raw scores stay identical.

## 15. Calibrating Judges with a Human-Labeled Dataset

Judge models can be biased, sensitive to prompt changes, or misunderstand rubrics. Maintain a calibration dataset verified by human labels.

Workflow:

1. Select representative cases covering routes, locales, difficulty levels, and failure modes.
2. Obtain at least one human label per criterion; high-stakes cases may need two reviewers.
3. Run the judge on the exact same inputs, rubric, and evidence.
4. Compare judge verdicts against human verdicts.
5. Compute agreement, false pass, and false fail rates.
6. Review disagreements and update rubrics/prompts when supported by evidence.
7. Re-run calibration whenever the judge model, rubric, or evaluator code changes.

Do not look only at overall agreement. False passes can be far riskier than false fails on high-risk tasks. Inspect the confusion matrix:

| | Human PASS | Human FAIL |
|---|---:|---:|
| Judge PASS | True pass | False pass |
| Judge FAIL | False fail | True fail |

Two ratios to track separately:

\[
FalsePassRate = \frac{JudgePass \cap HumanFail}{HumanFail}
\qquad
FalseFailRate = \frac{JudgeFail \cap HumanPass}{HumanPass}
\]

`FalsePassRate` measures the proportion of human-labeled `FAIL` cases that the judge marked `PASS`. `FalseFailRate` measures the proportion of human-labeled `PASS` cases that the judge rejected. The two ratios have different denominators, so neither replaces overall agreement.

For the factuality criterion, a false pass means the judge accepted an answer that a reviewer marked wrong. That signal often deserves priority attention.

## 16. Measuring Uncertainty and Sample Size

A pass rate from 20 cases has much higher uncertainty than the same pass rate from 2,000 cases.

Dashboards should show:
- `PASS` count and `FAIL` count.
- Evaluated sample size.
- Confidence interval.
- Evaluation window or run ID.
- Sampling method and dataset version.

You can use a Wilson confidence interval for pass rates to avoid poor approximations on small samples or proportions near 0 or 1. Do not compute intervals for cohorts with a zero denominator.

When comparing two releases, prefer running the same dataset cases, criterion, judge model, and rubric. For independent case sets, compare proportions and confidence intervals; when the same cases run on both releases, paired-outcome analysis is more informative because it reduces inter-case variance.

Do not declare a regression from a few percentage points' shift if the sample size is tiny or confidence intervals overlap heavily. For critical decisions, apply proper statistical tests and inspect failed cases.

## 17. Avoiding Sampling Bias in Online Evaluation

Online evaluation typically scores only a fraction of production traffic. Sampling policies can skew scores if they are unrepresentative.

For instance, scoring only short, simple requests inflates pass rates. Scoring only thumbs-down requests depresses pass rates relative to all traffic.

Ensure you:

- Stratify sampling by route/feature, locale, model family, and complexity.
- Keep cohort sampling ratios consistent and record the sampling policy version.
- Include both successful requests and retried/escalated requests.
- Track missing data and sample exclusions.
- Use deterministic sampling when reproducibility is needed.
- Boost sampling for critical failure modes, but report those separately as a targeted sample.

If you oversample rare failures, do not treat the raw pass rate of the oversampled cohort as the global production rate. Either weight by population share or display cohorts separately.

## 18. Offline, Online, and Human Evaluation

| Type | Purpose | Characteristics |
|---|---|---|
| Offline dataset evaluation | Compare prompt/model/pipeline pre-release | Fixed dataset and rubric; can run exhaustively |
| Online sampled evaluation | Detect drift on live traffic | Sampling, async queues, privacy policies |
| Human review | Validate judges and evaluate hard cases | Slower, essential for calibration |
| Adjudication | Resolve disagreements across judges/reviewers | Focused on high-risk or disputed cases |

Do not blend these sources into a single pass rate. Attach a `source` label or filter separately to compare matching cohorts.

An offline dataset can be re-run on every release. An online sample shifts with live traffic. Human review may oversample failures. Each source has its own goal and denominator.

## 19. Versioning Evaluation Runs

Each evaluation result should store at minimum:

| Field | Purpose |
|---|---|
| `evaluation_run_id` | Groups results belonging to the same run |
| `dataset_version` | Dataset and gold evidence version |
| `case_id` | Look up the case in the evaluation store |
| `criterion` | Relevance, factuality, groundedness, tool correctness, etc. |
| `source` | `offline`, `online_sampled`, `human_review` |
| `prompt_version` | Prompt used to generate the response |
| `generator_model` | Model that generated the answer |
| `judge_model` | Model that scored the answer |
| `rubric_version` | Evaluation rules |
| `evaluator_version` | Adapter/evaluator code version |
| `terminal_outcome` | `PASS`, `FAIL`, `ERROR`, `INVALID`, `SKIPPED`, etc. |
| `score` | Numeric score if applicable |
| `timestamps` | Selected, started, completed |
| `trace_id` | Trace execution back when needed |

Detailed IDs and timestamps belong in a database/event store. Prometheus should hold only bounded-cardinality labels such as `criterion`, `source`, `model_family`, and controlled release versions.

If the dataset or rubric changes, create a new run/version. Never overwrite old results, as that destroys reproducibility and comparability.

## 20. Defining Metric Names for the Evaluation Pipeline

An application metric schema might look like:

~~~text
app_ai_eval_eligible_cases_total{criterion,source,dataset_version}
app_ai_eval_selected_cases_total{criterion,source,dataset_version}
app_ai_eval_applicable_cases_total{criterion,source,dataset_version}
app_ai_eval_cases_total{criterion,outcome,source,prompt_version,judge_family}
app_ai_eval_attempts_total{criterion,result,error_class,judge_family}
app_ai_eval_duration_seconds
app_ai_eval_pending_cases{source,queue}
app_ai_eval_score{criterion,judge_family}
app_ai_eval_human_reviews_total{criterion,agreement}
~~~

Meaning:

- `eligible`: case-criterion pairs in scope.
- `selected`: case-criterion pairs chosen for the run.
- `applicable`: case-criterion pairs that actually apply.
- `cases`: terminal outcomes, recorded once per case-criterion in a run.
- `attempts`: each judge invocation, including retries.
- `duration`: duration of a single attempt.
- `pending`: cases currently waiting.
- `score`: distribution of normalized scores.
- `human_reviews`: calibration/review counts by agreement.

These metrics are a proposed application schema; not all of them are emitted automatically by Spring AI. Spring AI provides the Evaluator API and observations for model operations; the application must translate evaluation results into business outcomes and metrics.

## 21. Counting Outcomes Exactly Once

A terminal case counter must increment only when a case transitions to its terminal state. Ensure the event handler is idempotent.

Example logic:

~~~java
enum EvaluationOutcome {
    PASS,
    FAIL,
    ERROR,
    INVALID,
    SKIPPED,
    NOT_APPLICABLE,
    INCONCLUSIVE
}

void recordTerminalOutcome(
        EvaluationCase evaluationCase,
        EvaluationOutcome outcome) {

    if (!terminalStateStore.compareAndSet(
            evaluationCase.id(),
            "PENDING",
            outcome.name())) {
        return;
    }

    meterRegistry.counter(
        "app.ai.eval.cases",
        "criterion", evaluationCase.criterion(),
        "outcome", outcome.name().toLowerCase(),
        "source", evaluationCase.source()
    ).increment();
}
~~~

This is illustrative pseudocode. In production, the compare-and-set must execute durably in a database or event store. Do not rely on an in-memory map, because worker restarts or message redeliveries can record terminal outcomes multiple times.

Case counters and attempt counters must be recorded at two distinct logical points. Each retry generates an attempt event; only the terminal state transition generates a case outcome event.

## 22. PromQL: Pass Rate by Criterion

Assume terminal outcomes are exported via `app_ai_eval_cases_total`.

One-hour factuality pass rate:

~~~promql
sum(rate(app_ai_eval_cases_total{
  criterion="factuality",
  outcome="pass"
}[1h]))
/
sum(rate(app_ai_eval_cases_total{
  criterion="factuality",
  outcome=~"pass|fail"
}[1h]))
~~~

Relevance pass rate:

~~~promql
sum by (prompt_version) (
  rate(app_ai_eval_cases_total{
    criterion="relevance",
    outcome="pass"
  }[1h])
)
/
sum by (prompt_version) (
  rate(app_ai_eval_cases_total{
    criterion="relevance",
    outcome=~"pass|fail"
  }[1h])
)
~~~

If there are no `PASS` or `FAIL` cases in the window, the denominator is zero and the query has no valid ratio. Display N/A or no data rather than forcing 0%.

For fixed evaluation runs, querying the evaluation store directly is often better than a Prometheus range window because each run has an explicit cohort and dataset version.

## 23. PromQL: Attempt Error and Invalid Response Rate

Assume attempt results are `completed`, `error`, and `invalid`:

~~~promql
sum(rate(app_ai_eval_attempts_total{
  result=~"error|invalid"
}[10m]))
/
sum(rate(app_ai_eval_attempts_total[10m]))
~~~

Break down by error class:

~~~promql
sum by (error_class) (
  rate(app_ai_eval_attempts_total{
    result=~"error|invalid"
  }[10m])
)
~~~

To isolate provider timeouts, filter `error_class="TIMEOUT"`. If `INVALID_OUTPUT` rises, check the judge prompt and response schema.

Do not place exception messages, raw responses, or case IDs into labels.

## 24. PromQL: Completion Coverage and Selection Rate

Completion coverage over applicable cases:

~~~promql
sum(rate(app_ai_eval_cases_total{
  outcome=~"pass|fail"
}[1h]))
/
sum(rate(app_ai_eval_applicable_cases_total[1h]))
~~~

Selection rate over eligible cases:

~~~promql
sum(rate(app_ai_eval_selected_cases_total[1h]))
/
sum(rate(app_ai_eval_eligible_cases_total[1h]))
~~~

Metrics must be recorded under the same cohort, criterion, source, and evaluation run scope. If one metric is emitted on enqueue and the other on completion, choose an appropriate window or report by run ID from the evaluation store.

Low completion coverage can result from judge outages, pending backlogs, skipped cases, or invalid outputs. Open outcome and reason breakdowns to pinpoint why.

## 25. PromQL: Pending Queue and Judge Latency

Pending cases:

~~~promql
sum by (queue) (
  app_ai_eval_pending_cases
)
~~~

P95 judge duration:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, judge_family) (
    rate(app_ai_eval_duration_seconds_bucket[5m])
  )
)
~~~

If pending count grows alongside P95 duration, workers may be congested or the provider may be slow. If pending count grows while judge duration holds steady, check enqueue rates, worker capacity, and the scheduler.

Add a queue-age metric if you want to catch individual cases waiting too long. A low pending count does not rule out a critical case getting stuck.

## 26. PromQL: Human Agreement and Judge Calibration

Assume the application records:

~~~text
app_ai_eval_human_reviews_total{criterion,agreement}
~~~

Agreement rate:

~~~promql
sum by (criterion) (
  rate(app_ai_eval_human_reviews_total{agreement="agree"}[24h])
)
/
sum by (criterion) (
  rate(app_ai_eval_human_reviews_total[24h])
)
~~~

This is raw agreement rate without adjusting for chance agreement or class imbalance. For multi-level labels or multiple reviewers, consider Cohen's kappa, weighted kappa, or Krippendorff's alpha as appropriate for your data design.

Track false-pass and false-fail separately on the calibration set. A judge with high overall agreement can still have an unacceptable false-pass rate on a critical criterion.

## 27. Which Panels Should the Dashboard Include?

An evaluator health/coverage dashboard can include:

| Row | Panel | Purpose |
|---|---|---|
| Quality | Pass rate by criterion | Track relevance/factuality/tool correctness |
| Quality | `PASS`/`FAIL` counts | Inspect numerator/denominator |
| Coverage | Eligible → selected → applicable → evaluated | Spot case drops across pipeline |
| Coverage | `ERROR`/`INVALID`/`SKIPPED`/`INCONCLUSIVE` | See why cases lack a verdict |
| Judge health | Attempt error rate by error class | Detect provider/evaluator outages |
| Judge health | Judge P95/P99 | Monitor scoring latency |
| Queue | Pending count and oldest age | Detect backlogs/stuck work |
| Calibration | Human agreement, false-pass, false-fail | Assess judge reliability |
| Release | Pass rate by prompt/model/rubric version | Detect regressions |
| Cost | Cost/evaluated case | Track evaluation overhead |

Every ratio should show sample size, evaluation window, source, and version. When the denominator is zero, show no data/N/A instead of 0%.

## 28. Alert: Judge Error Rate Increasing

Example Prometheus alert when attempt error rate exceeds 5% with sufficient attempts:

~~~yaml
groups:
  - name: spring-ai-evaluation
    rules:
      - alert: EvaluationJudgeAttemptErrorRateHigh
        expr: |
          (
            sum(rate(app_ai_eval_attempts_total{
              result=~"error|invalid"
            }[10m]))
            /
            sum(rate(app_ai_eval_attempts_total[10m]))
          ) > 0.05
          and
          sum(increase(app_ai_eval_attempts_total[10m])) >= 50
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Evaluation judge errors are elevated"
          description: "Inspect timeout, rate limit, invalid output and evaluator traces."
~~~

The 5% threshold and 50-attempt minimum are examples. Tune them to your baseline, provider, and how critical the evaluation pipeline is.

If a judge outage severely reduces quality coverage, a coverage alert can carry higher severity. Do not page on a single failed attempt if retries succeed and user-facing SLOs are unaffected.

## 29. Alert: Evaluation Coverage Dropping or Pending Backlog Growing

Example low coverage alert:

~~~yaml
groups:
  - name: spring-ai-evaluation-coverage
    rules:
      - alert: EvaluationCompletionCoverageLow
        expr: |
          (
            sum(rate(app_ai_eval_cases_total{
              outcome=~"pass|fail"
            }[30m]))
            /
            sum(rate(app_ai_eval_applicable_cases_total[30m]))
          ) < 0.90
          and
          sum(increase(app_ai_eval_applicable_cases_total[30m])) >= 100
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Evaluation completion coverage is below target"
          description: "Inspect skipped, pending, error and invalid outcomes."
~~~

Example pending backlog alert:

~~~yaml
- alert: EvaluationPendingBacklogHigh
  expr: sum(app_ai_eval_pending_cases) > 500
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Evaluation queue backlog is high"
    description: "Check worker capacity, enqueue rate and judge provider latency."
~~~

The 90% coverage and 500-case pending thresholds are examples. With intentional online sampling, a low selection rate can be expected; alerts should measure completion coverage over selected applicable cases.

## 30. Alert: Quality Pass Rate Dropping

Quality alerts should tie to criterion, sample size, and version. Example:

~~~yaml
groups:
  - name: spring-ai-quality-gates
    rules:
      - alert: FactualityPassRateBelowTarget
        expr: |
          (
            sum(rate(app_ai_eval_cases_total{
              criterion="factuality",
              outcome="pass"
            }[1h]))
            /
            sum(rate(app_ai_eval_cases_total{
              criterion="factuality",
              outcome=~"pass|fail"
            }[1h]))
          ) < 0.90
          and
          sum(increase(app_ai_eval_cases_total{
            criterion="factuality",
            outcome=~"pass|fail"
          }[1h])) >= 100
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Factuality pass rate is below target"
          description: "Compare prompt/model versions and inspect failed cases."
~~~

This is an illustrative online-sample alert. For offline evaluation runs, release gates should evaluate the full fixed cohort of a completed run; never substitute a production sliding window for a dataset gate.

If judge error rates or coverage are unhealthy, do not trust the pass rate as complete. Quality panels may look fine simply because hard cases failed to get scored.

## 31. Investigation Workflow When Pass Rate or Coverage Is Abnormal

Follow this order:

1. Confirm the source: offline run, online sample, or human review?
2. Check eligible, selected, applicable, and evaluated counts.
3. Inspect terminal outcome breakdowns: `PASS`, `FAIL`, `ERROR`, `INVALID`, `SKIPPED`, `INCONCLUSIVE`.
4. Check attempt error classes, retry counts, and judge provider status.
5. Check pending counts, oldest queue age, and worker utilization.
6. Compare judge model, rubric version, evaluator code, and threshold version.
7. Compare generator model, prompt version, tool-set, and retrieval/index version.
8. Open failed cases and traces; inspect inputs, retrieved evidence, and judge feedback.
9. Check the calibration set and human disagreements.
10. Decide: fix the evaluator, retry transient failures, adjust sampling, roll back the candidate, or update the rubric.

Do not change a rubric just to push pass rates up. First determine whether actual answer quality changed or the evaluator changed how it scores.

## 32. Cardinality and Data Protection

Metric labels need a bounded value set:

- `criterion`: `relevance`, `factuality`, `groundedness`, `tool_selection`, `citation`.
- `outcome`: `pass`, `fail`, `error`, `invalid`, `skipped`, `not_applicable`, `inconclusive`.
- `source`: `offline`, `online_sampled`, `human_review`.
- `error_class`: `timeout`, `rate_limited`, `provider_5xx`, `invalid_output`, `parse_error`, `internal`.
- `judge_family`/`model_family`: controlled model catalog.
- `prompt_version`/`rubric_version`: release versions with bounded lifecycles.

Never use case ID, evaluation run ID, user ID, conversation ID, trace ID, or raw prompts as metric labels. Store those in the evaluation store or traces.

Judge inputs may contain prompts, completions, retrieved documents, and tool results. Apply redaction, access control, and retention policies. Do not enable raw content logging just to debug pass rates.

## 33. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Counting `ERROR` as `FAIL` | Artificially lowers generator score | Separate quality outcomes from judge health |
| Omitting `ERROR` from dashboards | Artificially inflates pass rate | Display attempt errors and coverage |
| Counting `SKIPPED` as `PASS` | Inflates pass rate without evidence | Record skipped reasons separately |
| Treating `PENDING` as fail | Reports regressions before jobs finish | Track queue backlog and deadlines |
| Counting retries as multiple cases | Corrupts denominator | Separate case outcomes from attempts |
| Showing percentages alone | Hides sample size | Display numerator/denominator |
| Ignoring eligible/selected counts | Misses sampling coverage gaps | Instrument each pipeline stage |
| Mixing offline and online runs | Compares mismatched cohorts | Filter by source and run |
| Changing judge alongside generator | Cannot isolate why scores changed | Pin judge/rubric or re-calibrate |
| No human calibration | Judge drift goes undetected | Maintain a human-labeled set |
| Sampling only easy cases | Biased pass rates | Stratify and audit sampling |
| Alerting on tiny samples | False positives | Enforce minimum sample size and confidence |
| Using case ID as a label | Unbounded cardinality growth | Store in evaluation store/traces |
| Missing pending age | Stuck cases go unnoticed | Track queue age and deadlines |

## 34. Self-Check Exercises

### Exercise 1 — High Pass Rate but Low Coverage

There are 100 eligible cases, 80 selected, 10 not applicable, 50 `PASS`, 10 `FAIL`, 5 `ERROR`, and 5 `PENDING`. What are the pass rate and completion coverage?

**Answer:** Applicable selected = 80 - 10 = 70. Pass rate = 50 / (50 + 10) = 83.3%. Completion coverage = 60 / 70 = 85.7%. Ten applicable cases still lack a valid verdict.

### Exercise 2 — Do Retries Increase Case Count?

A case times out twice and returns `FAIL` on the third call. How many case outcomes and how many attempts occurred?

**Answer:** One terminal case outcome (`FAIL`) and three judge attempts, two of which errored.

### Exercise 3 — Judge Error or Answer Fail?

The judge provider returns HTTP 429 before sending a response. What outcome should be recorded?

**Answer:** An attempt `ERROR` with error class `RATE_LIMITED`. Once the retry policy finishes without scoring, record terminal case `ERROR`. Never record `FAIL`.

### Exercise 4 — Judge Output Violates Schema

The judge returns JSON missing the verdict field. Is this `FAIL` or `INVALID`?

**Answer:** `INVALID`, because no valid judgment exists. Record a parse/schema error and retry per policy if transient.

### Exercise 5 — Not Applicable

A case requires no tools, yet the tool correctness evaluator ran. What should the outcome be?

**Answer:** `NOT_APPLICABLE`, not `PASS`. The case has no tool expectation to check.

### Exercise 6 — Judge Agreement Drops

Pass rate stays constant, yet human agreement drops from 94% to 78% after switching judge models. What should you investigate?

**Answer:** Calibration set, false-pass/false-fail rates, judge prompts, rubric compatibility, and score thresholds. A steady pass rate does not prove the judge remains trustworthy.

### Exercise 7 — Sudden Spike in Online Pass Rate

Pass rate jumps from 88% to 99%, while selected cases drop by 80% and most complex cases stop being selected. Can you conclude quality improved?

**Answer:** No. This may be sampling bias. Compare cohorts and sampling policies, check selection rates by difficulty/route, and re-run on a fixed dataset.

### Exercise 8 — Pending Backlog Growing

Pending cases rise from 100 to 2,000 while judge P95 stays unchanged. What should you check?

**Answer:** Enqueue rate, worker capacity, scheduler, queue consumer lag, and retry backlogs. Stable per-attempt latency does not mean pipeline throughput is keeping up.

## 35. Pre-Launch Checklist for Evaluator Dashboards

- [ ] Distinct terminal outcomes exist for `PASS`, `FAIL`, `ERROR`, `INVALID`, `SKIPPED`, `NOT_APPLICABLE`, and `INCONCLUSIVE`?
- [ ] `PENDING` is tracked as an in-progress state?
- [ ] Case outcomes are separated from judge attempts?
- [ ] Retries do not inflate the case denominator?
- [ ] Pass rate computes strictly `PASS / (PASS + FAIL)`?
- [ ] Attempt error rate uses all judge attempts as its denominator?
- [ ] Eligible, selected, applicable, and evaluated counts are tracked?
- [ ] Completion coverage and selection rate are displayed?
- [ ] Breakdowns exist by error class and skipped reason?
- [ ] Judge P95/P99, pending count, and queue age are monitored?
- [ ] A human-labeled calibration dataset exists?
- [ ] False-pass, false-fail, and agreement metrics are tracked?
- [ ] Sample sizes, confidence intervals, sources, and versions are shown?
- [ ] Offline, online sampled, and human review cohorts are separated?
- [ ] Dataset, generator, judge, rubric, and evaluator versions are pinned?
- [ ] Metric labels have bounded cardinality?
- [ ] Alerts exist for judge errors, coverage, backlog, and quality regressions?
- [ ] Runbooks link from alerts to cases, traces, and releases?

## 36. References

1. [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): Evaluator API, RelevancyEvaluator, and FactCheckingEvaluator.
2. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): model observations, metrics, and traces.
3. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics, histograms, and Actuator endpoints.
4. [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): counters, failures, in-progress work, and latency.
5. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram buckets and quantiles.
6. [NIST — AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework): governing, measuring, and monitoring AI risks.
7. [OpenTelemetry — Signals](https://opentelemetry.io/docs/concepts/signals/): metrics, traces, logs, and context propagation.

*The metric names, outcome states, PromQL queries, and alert thresholds in this lesson are illustrative application-defined schemas. Align the state machine and denominators with your actual pipeline, verify metric exposition, pin judge/rubric versions, and validate judge quality with human-labeled cases before using dashboards as release gates.*
