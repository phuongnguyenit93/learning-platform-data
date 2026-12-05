# Designing Appropriate SLIs, SLOs, and Alert Thresholds

## 1. Starting from User Experience

A dashboard can display hundreds of metrics yet still fail to answer the key question: are users getting accurate results on time and reliably enough?

In a Spring AI application, a single request may traverse an HTTP endpoint, ChatClient, multiple model operations, advisors, retrieval, and tool executions. Each piece might succeed technically while the final answer is wrong. Therefore, targets must be defined at the user boundary, while internal components are measured for diagnosis.

Three foundational concepts:

- **SLI (Service Level Indicator):** a metric quantifying one aspect of service behavior, such as request success rate or factuality pass rate.
- **SLO (Service Level Objective):** a target set for an SLI over a time window or evaluation run, such as 99.9% of valid requests succeeding over 30 days.
- **Error budget:** the permissible share of bad events allowed under an SLO. The budget shows how much room remains before breaching the objective.

SLOs align engineering teams on what constitutes good service. SLO-based alerts help operations prioritize incidents that impact users instead of reacting to every metric fluctuation.

This lesson belongs to the **Dashboards and Alerting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality with datasets, relevance and fact-checking criteria, and RAG/tool calling tests; while measuring metrics, traces, cost, and latency to spot degradations across prompt, model, and pipeline versions.

After this lesson, you will be able to:

1. Choose SLIs at the proper user boundary and distinguish them from diagnostic metrics.
2. Write SLOs for availability, latency, answer quality, evaluator health, and cost.
3. Calculate error budgets and burn rates.
4. Select alert thresholds based on user impact and budget burn speed.
5. Use multi-window, multi-burn-rate alerts to cut alert noise.
6. Combine quality gates, coverage, and judge health to avoid false conclusions.
7. Design runbooks, owners, and response policies when budgets run out.

## 2. Distinguishing SLIs from Diagnostic Metrics

Not every metric is an SLI. An SLI must directly reflect a service property that users or the product care about.

| Metric | Role | Is It an SLI? |
|---|---|---|
| User request success ratio | Measures requests completing per contract | Yes |
| ChatClient P95 duration | Can represent invocation experience | Yes, if aligned with user journey |
| Model provider P95 | Diagnoses provider latency | Usually diagnostic |
| CPU utilization | Diagnoses saturation | Not directly |
| VectorStore query latency | Diagnoses retrieval | Only if retrieval latency is a direct commitment |
| Factuality pass rate on golden dataset | Measures release quality | Can be a release quality SLI |
| Judge HTTP 429 rate | Measures evaluator/provider health | Diagnostic or evaluator SLI |
| Tokens per task | Measures efficiency and cost | Can be an efficiency SLI |

A good SLI clearly specifies the event, good event, bad event, denominator, data source, and measurement window. Without a clear contract, two teams can interpret the same number in conflicting ways.

Use CPU, provider errors, advisor duration, and tool duration to pinpoint root causes when an SLI degrades. You do not need to turn every diagnostic metric into a paging alert.

## 3. Identifying the User Journey and Measurement Boundaries

Before choosing thresholds, map out a concrete user flow.

~~~text
User submits a question
  -> HTTP request accepted
  -> ChatClient invocation
      -> retrieve context
      -> model operation
      -> optional tool call
      -> model operation
  -> answer returned to user
  -> optional asynchronous evaluation
~~~

There are at least three distinct boundaries here:

- HTTP request: the service receives and returns the request.
- ChatClient invocation: the AI pipeline processes prompts and advisors.
- Evaluation task: a judge runs post-response to measure quality.

Availability and latency SLOs should prioritize boundaries felt by the user. Model operations, tools, and VectorStore are diagnostic components for root-cause analysis.

Do not sum HTTP counts, ChatClient counts, and model operation counts. A single HTTP request can produce multiple model operations. Every SLI needs one consistent event unit.

## 4. Writing a Measurement Contract for Each SLI

Every SLI should have a measurement contract containing:

| Field | What to Specify |
|---|---|
| Name | Clear SLI name |
| User promise | Property the user relies on |
| Event unit | One HTTP request, user turn, case, or task |
| Eligible events | Events within scope |
| Good event | Condition counted as good |
| Bad event | Condition counted as bad |
| Exclusions | Excluded events and rationale |
| Source | Metrics, event store, evaluator, or billing data |
| Window | 5 minutes, 30 days, one release, or one evaluation run |
| Owner | Responsible team |
| Runbook | Action when the SLI breaches |

Example measurement contract for request availability:

- Event unit: one request to the Q&A endpoint.
- Eligible: requests with valid input accepted for processing.
- Good: response completes per API contract without server/provider errors causing task failure.
- Bad: timeouts, server errors, provider failures without successful fallback, or requests unable to return a valid contract response.
- Exclusions: requests rejected for invalid input or unauthorized callers, if excluded from service errors under the contract.
- Window: rolling 30 days.

Exclusions must be agreed upon upfront. Never exclude hard-to-handle errors after seeing them hurt the SLO.

## 5. Choosing Event-Based SLIs vs. Time-Based SLIs

There are two common ways to measure availability:

- **Event-based:** ratio of good requests to total eligible requests.
- **Time-based:** proportion of time the service is in an available state.

For AI APIs, event-based SLIs usually capture per-request experience more accurately:

\[
AvailabilitySLI =
\frac{GoodRequests}{EligibleRequests}
\]

Example: 999,000 good requests out of 1,000,000 eligible requests:

\[
AvailabilitySLI = 99.9\%
\]

Time-based SLIs fit services with crisp up/down states, but can hide partial request failures while the service still appears "up".

Do not interpret an error budget in minutes if the SLO is defined over request events. The two budgets use different units.

## 6. Designing an Availability SLI for Spring AI

An endpoint can return HTTP 200 even when the AI workflow fails to produce an answer meeting its contract. Hence, the application layer should record the terminal outcome of each user request.

Illustrative application-defined metric:

~~~text
app_ai_user_requests_total{route,result}
~~~

Here `route` comes from a bounded set such as `chat`, `rag`, or `agent`; `result` is `good` or `bad`.

PromQL availability error ratio:

~~~promql
sum(rate(app_ai_user_requests_total{result="bad"}[5m]))
/
sum(rate(app_ai_user_requests_total[5m]))
~~~

Availability SLI:

~~~promql
1 -
(
  sum(rate(app_ai_user_requests_total{result="bad"}[5m]))
  /
  sum(rate(app_ai_user_requests_total[5m]))
)
~~~

The counter must be incremented exactly once per terminal user request outcome. If a request falls back to another provider and finishes successfully, it can count as `good` at the user boundary while logging provider failure/fallback in diagnostic metrics.

Clearly define cancellations, client disconnects, invalid inputs, authorization rejections, and timeouts. Do not let each endpoint classify outcomes differently.

## 7. Designing a Latency SLI by User Threshold

A latency SLI should measure the proportion of requests completing within a threshold rather than relying solely on the mean.

\[
LatencySLI(T) =
\frac{RequestsWithDuration \le T}
{EligibleRequests}
\]

Example SLO: 95% of RAG requests complete within 4 seconds.

Application-recorded histogram metric:

~~~text
app_ai_request_duration_seconds
~~~

PromQL good-event ratio:

~~~promql
sum(rate(app_ai_request_duration_seconds_bucket{route="rag",le="4"}[5m]))
/
sum(rate(app_ai_request_duration_seconds_count{route="rag"}[5m]))
~~~

The `le="4"` bucket must be configured and exported to Prometheus. Timed-out requests must still be recorded as bad events; if the timer records only successful responses, the latency SLI becomes artificially optimistic.

You can maintain multiple latency SLIs for different UX patterns, such as synchronous responses versus streaming responses. Do not apply a single threshold across every route.

## 8. Setting Latency SLOs for Streaming

With streaming, completion time and time to start responding represent two distinct experiences.

| SLI | What It Measures | Illustrative SLO |
|---|---|---:|
| TTFT | Time to first content chunk | 95% under 1.5 seconds |
| Stream completion | Time to terminal completion | 95% under 8 seconds |
| Inter-chunk latency | Interval between chunks | 95% under 500 ms |

Thresholds are examples. The application must instrument TTFT and inter-chunk latency explicitly; ChatClient stream duration does not automatically expose TTFT.

If users can read and act while streaming progresses, TTFT may matter more than completion time. If the task requires a complete JSON payload or document, completion time and response validity may matter more.

Separate cancellations from completions. A stream closed by the client does not mean the model finished responding.

## 9. Designing Quality SLIs for Answers

Quality SLIs measure output content, for example:

- Relevance pass rate.
- Factuality pass rate.
- Groundedness pass rate.
- Citation correctness.
- Retrieval recall@k.
- Tool selection/argument correctness.
- Business task success.

With an evaluator, pass rate is calculated over valid evaluation outcomes:

\[
QualityPassRate =
\frac{PASS}{PASS + FAIL}
\]

`ERROR`, `INVALID`, `SKIPPED`, `NOT_APPLICABLE`, `INCONCLUSIVE`, and `PENDING` must not enter the pass rate. However, maintain separate SLIs for completion coverage and judge health so pass rate does not mask missing data.

Spring AI provides the Evaluator API, RelevancyEvaluator, and FactCheckingEvaluator to evaluate queries, responses, and contexts. Translating verdicts into quality metrics, states, and SLOs is the responsibility of the application's evaluation pipeline.

Documentation: [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html).

## 10. Do Not Use One Quality SLO for Both Offline and Online

Offline evaluation and online sampled evaluation have different characteristics.

| Type | Cohort | How to Apply SLO/Gate? |
|---|---|---|
| Offline release evaluation | Fixed golden dataset | Release gate across the entire cohort |
| Online sampled evaluation | Production traffic sample | Rolling quality SLI, paired with coverage and sampling policy |
| Human review | Reviewer-selected cases | Dedicated calibration and audit SLI |
| Adjudication | Disputed/high-risk cases | Track resolution and review SLA |

Example offline gate:

- Factuality pass rate at least 95%.
- Relevance pass rate at least 94%.
- Tool selection accuracy at least 97%.
- All required cases have a valid terminal outcome.
- Judge calibration stays within agreed false-pass limits.

Example online SLO:

- Factuality pass rate at least 92% on validly scored cases.
- Completion coverage at least 95% on selected applicable cases.
- Judge attempt error rate below 2%.
- At least 500 evaluated cases within a 24-hour window.

These thresholds are illustrative, not universal standards. Offline gates require a fixed cohort; online SLIs must document the sampling policy and track sample representativeness.

## 11. Pairing Quality Pass Rate with Coverage and Judge Health

If you track only quality pass rate, a judge outage can shrink the sample while leaving the percentage high. Therefore, define a linked set of SLIs:

| SLI | Denominator | Purpose |
|---|---|---|
| Quality pass rate | `PASS + FAIL` | Quality among scored cases |
| Completion coverage | `(PASS + FAIL) / selected applicable` | Evaluation completeness |
| Judge attempt error rate | `(ERROR + INVALID) / all attempts` | Evaluator stability |
| Pending age | Pending cases | Pipeline latency |
| Calibration agreement | Human-reviewed cases | Judge trustworthiness |

Suppose quality pass rate is 98%, yet coverage is only 30% and judge error rate is 50%. You cannot conclude production quality is at 98%; the evaluation data is not reliable enough.

You can set independent targets for each SLI. If a supporting SLI breaches, mark the quality dashboard as `incomplete` or `degraded`.

## 12. Setting SLOs for Evaluator Health

An evaluator is its own service/pipeline. If evaluation plays a critical role in release gates or monitoring, it needs its own SLOs.

Examples:

- 99% of judge attempts complete validly within 10 seconds.
- At least 98% of selected applicable cases receive a valid `PASS` or `FAIL` verdict within 15 minutes.
- Pending case age P95 under 5 minutes.
- Invalid judge output below 0.5%.
- Evaluator cost per case within budget.

Attempt success is not the same as case success. A single case may retry multiple times. Therefore, separate attempt-level SLIs from case-level completion SLIs.

Never let a judge failure fail user requests when evaluation runs asynchronously. Set separate availability targets for the serving path and the evaluation path.

## 13. Designing Efficiency and Cost SLIs

Cost generally fits budget/efficiency guardrails better than availability SLOs.

SLIs you can track:

- Cost per successful task.
- Tokens per user turn.
- Model operations per ChatClient invocation.
- Cost by feature/model.
- Proportion of operations missing pricing/usage metadata.
- Daily spend versus budget.

Example targets:

- Cost per successful RAG task does not exceed $0.02 on the standard cohort.
- Tokens per chat turn do not rise more than 20% over baseline for comparable traffic.
- Projected daily spend does not exceed feature budget.
- Unpriced model operations equal 0 after releasing a new model.

Thresholds should reflect actual pricing tables and business value. If cost rises because quality improved substantially, evaluate the trade-off rather than automatically treating it as an outage.

Never call token usage "cost" without applying a rate card. Never treat unknown pricing as zero.

## 14. Choosing SLO Windows and Reporting Periods

SLOs can use rolling windows or calendar windows.

| Window | Advantage | Limitation |
|---|---|---|
| Rolling 30 days | Continuously reflects recent state | Needs long query windows and recording rules |
| Calendar month | Aligns easily with reports/billing | Sparse data at month start |
| 7 days | Spots recent shifts quickly | Sensitive to low-traffic noise |
| Per release/run | Ideal for offline quality gates | Does not reflect live traffic |
| 24 hours | Fits online sampled quality | Needs sufficient samples and seasonality handling |

API availability SLOs typically suit a rolling 28- or 30-day window. Quality release gates belong per evaluation run. Cost budgets often follow daily/monthly billing cycles. Do not force every SLI onto the same window.

## 15. Computing Error Budgets from SLOs

For an event-based SLO:

\[
AllowedErrorRatio = 1 - SLO
\]

If the SLO is 99.9%:

\[
AllowedErrorRatio = 1 - 0.999 = 0.001
\]

That means 0.1% of eligible events may be bad events during the period.

If the period sees 1,000,000 valid requests:

\[
ErrorBudget = 1,000,000 \times 0.001 = 1,000
\]

The application has an estimated budget of 1,000 bad requests in that period.

For a time-based 99.9% SLO over 30 continuous days:

\[
30 \times 24 \times 60 \times 0.001 = 43.2\text{ minutes}
\]

43.2 minutes applies strictly to time-based availability over a 30-day month. Never use minutes to interpret an event-based request budget.

## 16. Computing Remaining Error Budget

Suppose the initial budget is 1,000 bad requests and 350 have been spent:

\[
RemainingBudget = 1,000 - 350 = 650
\]

\[
BudgetConsumed = \frac{350}{1,000} = 35\%
\]

Dashboards should display:

- Initial budget.
- Recorded bad events.
- Remaining budget.
- Percentage of budget consumed.
- Current burn rate.
- End-of-period projection at the current burn rate.

Do not display just a bare 0.04% error ratio. If that is the cumulative bad-event ratio across the full SLO window, under a 99.9% SLO it equals 40% of the error budget already spent. Over a shorter window, express it as a burn rate rather than calling it the share of the full period's budget consumed.

## 17. What Is Burn Rate?

Burn rate measures how fast the error budget is being consumed relative to the sustainable rate:

\[
BurnRate =
\frac{ObservedErrorRatio}
{AllowedErrorRatio}
\]

With a 99.9% SLO, the allowed error ratio is 0.001.

- Error ratio 0.001 → burn rate 1.
- Error ratio 0.005 → burn rate 5.
- Error ratio 0.0144 → burn rate 14.4.

A burn rate of 1 means the budget is being consumed at the exact pace to hit zero right at the end of the SLO window if the error rate holds. A burn rate of 14.4 means consumption is 14.4 times faster than sustainable.

Burn rate should be computed on event-based SLIs with accurate denominators. Do not treat model-operation error rate as the burn rate of the user-request SLO.

## 18. Deriving Alert Thresholds from Budgets Instead of Guessing Numbers

An alert threshold should answer:

- How much of the budget will the current error rate consume?
- How soon will the budget run out if unaddressed?
- Is user impact severe enough to page?
- Is there enough traffic/samples to conclude anything?
- Does the alert have a concrete action and owner?

Example with a 99.9% SLO and 0.1% budget:

- Burn rate 14.4 equals a 1.44% error ratio.
- Burn rate 6 equals a 0.6% error ratio.
- Burn rate 1 equals a 0.1% error ratio.

Do not pick 5% for every route merely because it is an easy number. A payment route or a workflow with side effects may demand a tighter threshold than a non-critical search route.

Final thresholds must be calibrated using real traffic, impact severity, detection latency, and operational response capacity.

## 19. Multi-Window, Multi-Burn-Rate Alerting

A short window alone can fire on a brief blip. A long window alone can detect issues too late. Multi-window alerts require both a long and a short window to breach simultaneously.

Reference example for a 99.9% SLO:

| Level | Burn Rate | Long Window | Short Window | Meaning |
|---|---:|---:|---:|---|
| Fast page | 14.4x | 1 hour | 5 minutes | Consumes ~2% of a 30-day budget in 1 hour |
| Slow page | 6x | 6 hours | 30 minutes | Consumes ~5% of budget in 6 hours |
| Ticket | 3x | 1 day | 2 hours | Consumes ~10% of budget in 1 day |
| Long-term watch | 1x | 3 days | 6 hours | Budget burning right at allowed pace; watch long-term trend |

These windows and burn rates are reference patterns from Google SRE. Adjust them to your SLO period, traffic, detection delay, and on-call goals. [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).

## 20. PromQL: Availability Error Ratio and Burn Rate

Assume the application counter is:

~~~text
app_ai_user_requests_total{route,result}
~~~

Where `result` takes `good` and `bad`.

Error ratio:

~~~promql
sum(rate(app_ai_user_requests_total{result="bad"}[5m]))
/
sum(rate(app_ai_user_requests_total[5m]))
~~~

Burn rate for a 99.9% SLO:

~~~promql
(
  sum(rate(app_ai_user_requests_total{result="bad"}[5m]))
  /
  sum(rate(app_ai_user_requests_total[5m]))
) / 0.001
~~~

In production, create recording rules for error ratio and burn rate to reuse across dashboards and alerts. If there are zero eligible events in the window, do not interpret the ratio as zero error; panels should display no data, and synthetic checks can help detect silent service outages.

## 21. Prometheus Alert Rule for Fast Pages

Example 14.4x multi-window alert for a 99.9% SLO:

~~~yaml
groups:
  - name: spring-ai-slo
    rules:
      - alert: AiRequestErrorBudgetBurnFast
        expr: |
          (
            (
              sum(rate(app_ai_user_requests_total{result="bad"}[1h]))
              /
              sum(rate(app_ai_user_requests_total[1h]))
            ) > (14.4 * 0.001)
          )
          and
          (
            (
              sum(rate(app_ai_user_requests_total{result="bad"}[5m]))
              /
              sum(rate(app_ai_user_requests_total[5m]))
            ) > (14.4 * 0.001)
          )
          and
          sum(increase(app_ai_user_requests_total[5m])) > 100
        for: 2m
        labels:
          severity: page
        annotations:
          summary: "AI request SLO budget is burning quickly"
          description: "Inspect user-facing errors, ChatClient traces and recent releases."
~~~

This rule is an example for an event-based 99.9% SLO. The minimum traffic floor of 100 events in 5 minutes is illustrative; for low-traffic routes, use synthetic monitoring or different windows.

Both the 1-hour and 5-minute windows must exceed the threshold for the alert to fire. `for: 2m` avoids firing on a fleeting spike. Do not make `for` so long that paging is delayed.

## 22. Slower Alerts for Sustained Burn Rates

Example ticket alert at 6x burn rate over 6 hours and 30 minutes:

~~~yaml
- alert: AiRequestErrorBudgetBurnSlow
  expr: |
    (
      sum(rate(app_ai_user_requests_total{result="bad"}[6h]))
      /
      sum(rate(app_ai_user_requests_total[6h]))
    ) > (6 * 0.001)
    and
    (
      sum(rate(app_ai_user_requests_total{result="bad"}[30m]))
      /
      sum(rate(app_ai_user_requests_total[30m]))
    ) > (6 * 0.001)
  for: 10m
  labels:
    severity: ticket
  annotations:
    summary: "AI request error budget is burning over a sustained period"
    description: "Review recurring failures and plan corrective work."
~~~

Page alerts fit situations demanding immediate action. Ticket alerts fit sustained errors that do not yet warrant waking on-call. Configure alert routing by severity and owner.

## 23. Choosing Latency SLO Thresholds

Latency SLOs should reflect the experience of each route and interaction style.

| Route/UX | SLI | Illustrative SLO |
|---|---|---:|
| Synchronous chat | Request finishes under 4s | 95% |
| RAG answer | Request finishes under 6s | 95% |
| Streaming chat | TTFT under 1.5s | 95% |
| Streaming chat | Stream finishes under 8s | 95% |
| Agent workflow | Task finishes under 15s | 90% |

These are starting points for discussion. Measure baselines on real traffic, group by route, and confirm with users what latency threshold makes the experience unacceptable.

Never use model P95 as the user latency SLO. ChatClient/HTTP duration includes advisors, tools, retrieval, and post-processing. Use component latency for diagnosis when user-facing SLIs degrade.

## 24. Choosing Quality SLO and Release Gate Thresholds

Quality thresholds depend on business risk. An internal lookup assistant and a transaction-executing workflow should not share the same bar.

Example policy:

| Criterion | Offline Release Gate | Online Sampled Target |
|---|---:|---:|
| Factuality pass rate | >= 95% | >= 92% |
| Relevance pass rate | >= 94% | >= 90% |
| Retrieval recall@5 | >= 90% | Track trend |
| Tool selection accuracy | >= 97% | >= 95% |
| Citation correctness | >= 98% | >= 95% |

Alongside pass rate, enforce conditions for:

- Minimum evaluated sample size.
- Completion coverage target.
- Judge attempt error threshold.
- Judge-human agreement/false-pass limit.
- Fixed dataset, rubric, and judge version within a comparison run.

Release gates use fixed evaluation runs and can block promotion. Online targets use production samples and alert once enough data accumulates. Never page on-call merely because an offline run has not finished yet.

## 25. Sample-Gated Quality Regression Alerts

Suppose the application exports terminal outcome counters:

~~~text
app_ai_eval_cases_total{criterion,outcome,source,prompt_version}
app_ai_eval_applicable_cases_total{criterion,source}
~~~

Example alert when factuality pass rate falls below 90%, with at least 500 evaluated cases over 24 hours:

~~~yaml
groups:
  - name: spring-ai-quality
    rules:
      - alert: FactualityPassRateBelowTarget
        expr: |
          (
            sum by (prompt_version) (increase(app_ai_eval_cases_total{
              criterion="factuality",
              outcome="pass",
              source="online_sampled"
            }[24h]))
            /
            sum by (prompt_version) (increase(app_ai_eval_cases_total{
              criterion="factuality",
              outcome=~"pass|fail",
              source="online_sampled"
            }[24h]))
          ) < 0.90
          and
          sum by (prompt_version) (increase(app_ai_eval_cases_total{
            criterion="factuality",
            outcome=~"pass|fail",
            source="online_sampled"
          }[24h])) >= 500
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Online factuality quality is below target"
          description: "Inspect failed cases, prompt/model versions and judge calibration."
~~~

The 90% and 500-case thresholds are examples. If quality pass rate drops due to judge errors or falling coverage, handle the evaluator-health alert separately and mark quality data incomplete.

For offline gates, use the evaluation store/run report instead of a sliding Prometheus window. A release candidate must be evaluated on a fixed cohort.

## 26. Setting SLOs for Coverage and Judge Errors

Example online evaluation SLOs:

- Completion coverage at least 95% on selected applicable cases.
- Judge attempt error rate no more than 2%.
- Pending age P95 under 5 minutes.
- Invalid judge output no more than 0.5%.

To analyze the same cohort, the attempt counter needs `criterion` and `source` labels; if the system does not yet export `source`, add this bounded label or split metrics per pipeline before using the queries below.

PromQL completion coverage for factuality on online sampled cases:

~~~promql
sum(rate(app_ai_eval_cases_total{
  criterion="factuality",
  source="online_sampled",
  outcome=~"pass|fail"
}[1h]))
/
sum(rate(app_ai_eval_applicable_cases_total{
  criterion="factuality",
  source="online_sampled"
}[1h]))
~~~

PromQL judge attempt error rate for the same cohort:

~~~promql
sum(rate(app_ai_eval_attempts_total{
  criterion="factuality",
  source="online_sampled",
  result=~"error|invalid"
}[10m]))
/
sum(rate(app_ai_eval_attempts_total{
  criterion="factuality",
  source="online_sampled"
}[10m]))
~~~

These are two distinct SLIs. Falling coverage may stem from a pending backlog or skip policies; rising attempt errors might still be recovered by retries. Inspect the breakdowns to pick the right action.

## 27. Cost Budgets and Efficiency Thresholds

Not every cost spike is an incident. Combine:

- Daily spend vs. budget.
- End-of-period forecast.
- Cost per successful task.
- Tokens per task.
- Model operations per task.
- Quality scores for the same feature/cohort.

Example alert projecting a feature exceeding its budget:

~~~promql
sum by (feature) (
  rate(app_ai_model_cost_usd_total[1h])
) * 86400
>
on (feature)
app_ai_feature_daily_budget_usd
~~~

This forecast assumes the current cost rate holds steady all day. For seasonal traffic, compare against a same-hour baseline or use a more suitable forecast.

A cost/task threshold might alert if cost rises more than 30% over baseline for the same feature across two consecutive windows, with at least 500 successful tasks. The 30% figure and 500-sample floor are illustrative; account for natural variance and business value.

Never downgrade models or truncate context solely to cut cost if factuality/relevance drops below the quality gate.

## 28. Choosing Severity: Page, Ticket, Warning, and Release Gate

| Severity | When to Use | Action |
|---|---|---|
| Page | Fast user-facing SLO burn, outage, or hard budget risk | On-call investigates immediately |
| Ticket | Slow budget burn or persistent recurring errors | Create owned work item |
| Warning | Provider 429s, rising P95, or queue growth while SLO holds | Monitor and investigate during business hours |
| Release gate | Offline quality/cost/latency threshold fails | Do not promote candidate |
| Quality review | Falling human agreement or judge drift | Review calibration set and rubric |

A good alert needs:
- Clear owner and severity.
- Firing condition tied to an SLO or concrete action.
- Links to runbooks and dashboards.
- Enough route/provider/model/release context to guide investigation.
- Resolution guidance and alert-clearing criteria.

Avoid alerting on every diagnostic metric. Alert fatigue causes on-call responders to miss critical signals.

## 29. Error Budget Policy: When to Slow Down Releases

An error budget is a decision tool for governing the pace of system changes.

Illustrative policy for a serving SLO:

| Budget Status | Release Policy |
|---|---|
| Below 50% budget spent and no burn alerts | Release under standard process |
| 50–80% budget spent early in period | Expand canary checks, review high-risk changes |
| Over 80% budget spent early in period | Prioritize reliability fixes, limit large rollouts |
| Budget exhausted | Freeze non-essential changes until SLO recovers or an exception is approved |

These tiers are examples that product and operations teams must agree upon. For AI quality, apply a dedicated policy: a failing factuality gate blocks prompt/model releases even when the availability budget has ample room left.

Never use leftover availability budget to excuse a quality regression. The two risk domains require separate budgets and gates.

## 30. Thresholds Need Minimum Traffic and Missing-Data Policies

A ratio computed from 3 requests does not carry the same confidence as one from 30,000 requests.

Alerts should specify:
- Minimum event count.
- Appropriate long/short windows.
- No-data handling.
- Synthetic monitoring for low-traffic routes.
- Rules for counter resets or scrape gaps.
- Properly scoped cohort/route filters.

When the denominator is zero, pass rates or error ratios are undefined. Never turn no data into 0% error or 0% quality. Dashboards should display N/A.

For online quality, minimum sample size must be large enough to detect meaningful regressions. For offline release evaluation, run the full required dataset or explicitly report missing cases before gating.

## 31. Selecting Thresholds from Baselines and Product Tolerance

Threshold design workflow:

1. Identify the user journey and event boundaries.
2. Measure baselines on representative data over a sufficiently long period.
3. Examine distributions, seasonality, and tail behavior.
4. Align with the product owner on minimum acceptable quality.
5. Define good/bad events and denominators.
6. Choose SLO targets, windows, and error budgets.
7. Pick burn-rate thresholds based on required response time.
8. Add minimum traffic/sample floors and no-data behavior.
9. Attach owners and runbooks to alerts.
10. Backtest rules on historical data and tune before enabling live paging.

Do not set an SLO equal to last week's best P99. Targets must be steady enough to show when the service genuinely breaks its promise.

## 32. Example SLO Suite for a RAG Assistant

Illustrative SLO suite:

| SLI | Target | Window/Cohort |
|---|---|---|
| User request availability | 99.9% | Rolling 30 days |
| RAG response latency under 6s | 95% | Rolling 30 days |
| Streaming TTFT under 1.5s | 95% | Rolling 30 days |
| Online factuality pass rate | >= 92% | 24h, minimum 500 evaluated cases |
| Online completion coverage | >= 95% | 24h |
| Judge attempt error rate | <= 2% | 10m/1h |
| Offline factuality release gate | >= 95% | Fixed golden dataset |
| Offline relevance release gate | >= 94% | Fixed golden dataset |
| Cost per successful RAG task | <= budget | Daily/weekly |

Replace these numbers with targets validated against UX, risk appetite, baselines, and product economics.

Do not merge these SLOs into a single score. When availability passes yet factuality fails, the system still fails to meet its product promise.

## 33. Runbook When an SLO Breaches

When an alert fires:

1. Verify the alert matches the right service, route, and time window.
2. Check SLI numerator/denominator and remaining error budget.
3. Open traffic, latency, error, and saturation dashboards.
4. Separate ChatClient, ChatModel, advisors, tools, and VectorStore.
5. Check provider 429/5xx, timeouts, retries, and fallbacks.
6. Open representative traces to pinpoint slow or failing spans.
7. For quality alerts, check evaluated samples, coverage, judge errors, and calibration.
8. Compare prompt/model/tool-set/index/rubric versions against baseline.
9. Decide whether to roll back, shrink canary traffic, switch providers, cap concurrency, or fix the pipeline.
10. Record the incident timeline, failed cases, trace IDs, and final decision.

After mitigation, verify the SLI recovers across both short and long windows. Never resolve an alert on the basis of a single clean scrape.

## 34. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Alerting on CPU instead of user outcomes | Pages when users are unaffected | Alert on SLIs; use CPU for diagnosis |
| Using model P95 as API SLO | Ignores advisor/tool/RAG overhead | Measure latency at the user boundary |
| Not defining eligible events | Denominators shift by query author | Write a measurement contract |
| Treating HTTP 200 as AI success | Misses wrong answers | Add business and quality SLIs |
| Using one SLO for offline and online | Mismatched cohorts | Separate release gates from online SLIs |
| Tracking pass rate alone | Judge outages hide coverage gaps | Pair with coverage and judge health |
| Alerting on single P95 spikes | False positives | Use SLO ratios and multi-window burn rates |
| Omitting minimum sample sizes | Tiny samples trigger alerts | Add traffic/sample floors |
| Using event budgets while reporting minutes | Wrong budget units | Separate event-based and time-based budgets |
| Setting `for` too long | Slow incident detection | Match windows to required response time |
| Merging quality and availability budgets | One dimension hides the other | Maintain separate SLOs/gates |
| Missing owners/runbooks | Alerts lead to no action | Attach owners and playbooks |

## 35. Self-Check Exercises

### Exercise 1 — Calculating Error Budget

Availability SLO is 99.9% with 2,000,000 eligible requests in the period. What is the error budget in bad requests?

**Answer:** Allowed error ratio = 0.001. Budget = 2,000,000 × 0.001 = 2,000 bad requests.

### Exercise 2 — Calculating Burn Rate

With a 99.9% SLO, the observed error ratio is 0.6%. What is the burn rate?

**Answer:** 0.006 / 0.001 = 6x.

### Exercise 3 — Good Availability, Poor Latency

99.95% of requests have no server errors, yet only 70% finish within 4 seconds. Which SLI is breaching?

**Answer:** Availability meets the 99.9% target, while the 95%-under-4s latency SLI is breaching. The two SLIs measure separate properties.

### Exercise 4 — Judge Outage

Factuality pass rate is 97%, yet completion coverage is 40% and judge error rate is 35%. Should you conclude the quality SLO is met?

**Answer:** No. Pass rate reflects only the scored subset; coverage and judge health are breaching. Quality results must be marked incomplete.

### Exercise 5 — Choosing Alert Windows

An error spike lasts 2 minutes and resolves on its own, leaving the 1h burn rate elevated while the 5m burn rate returns to normal. Should the 1h/5m multi-window alert page?

**Answer:** No, if the short window no longer exceeds the threshold. That is the exact purpose of multi-window alerts: filtering out transient spikes that have already stopped.

### Exercise 6 — Event Budget or Time Budget?

A monthly SLO is 99.9% over request events. Can you state the service is allowed 43.2 minutes of downtime?

**Answer:** No. 43.2 minutes applies only to time-based availability over 30 days; an event-based budget is measured in allowed bad requests.

### Exercise 7 — Cost Rises Alongside Workload

Daily spend rises 50%, task volume rises 50%, cost per successful task holds steady, and quality is unchanged. Is this a cost efficiency regression?

**Answer:** Not yet. Total spend grew because workload grew; per-task efficiency remained steady. Check overall budget and capacity.

### Exercise 8 — Release Gate

A candidate model improves relevance, yet factuality is below the release threshold. Availability SLO is very healthy. Should you promote it?

**Answer:** No, if factuality is a required gate. Availability budget does not substitute for a quality gate.

## 36. Pre-Launch Checklist Before Enabling Production Alerts

- [ ] Every SLI has a measurement contract and owner?
- [ ] Event units and eligible denominators are clearly defined?
- [ ] Availability is measured at the user boundary?
- [ ] Latency SLIs use thresholds tailored per route/UX?
- [ ] Streaming tracks TTFT and completion metrics where needed?
- [ ] Quality pass rates are paired with coverage and judge health?
- [ ] Offline release gates are separated from online sampled SLOs?
- [ ] SLO targets are grounded in UX, baselines, and risk?
- [ ] Error budgets use the right event-based or time-based units?
- [ ] Burn-rate and multi-window thresholds have been simulated?
- [ ] Alerts include minimum traffic/sample floors and no-data policies?
- [ ] Cost budgets include rate cards/versions and unknown-cost handling?
- [ ] Page, ticket, warning, and release gate alerts have distinct routing?
- [ ] Every alert has an owner, dashboard link, and runbook?
- [ ] Rules have been backtested against historical data?
- [ ] An error budget policy defines actions when budgets run dry?
- [ ] Investigation and rollback procedures have been rehearsed?

## 37. References

1. [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): error budgets, burn rates, and multi-window alerting.
2. [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLIs, SLOs, SLAs, and target selection.
3. [Prometheus — Alerting](https://prometheus.io/docs/practices/alerting/): symptom-based alerts, routing, and reducing alert noise.
4. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram buckets and latency quantiles.
5. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient, ChatModel, advisor, tool, and VectorStore observations.
6. [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): Evaluator, RelevancyEvaluator, and FactCheckingEvaluator.
7. [OpenTelemetry — Signals](https://opentelemetry.io/docs/concepts/signals/): metrics, traces, logs, and context propagation.

*The SLO targets, quality thresholds, PromQL queries, and alert windows in this lesson are design examples. Before enabling live paging, validate event contracts, denominators, histogram buckets, traffic floors, owners, and runbooks using real data. SLOs should be reviewed periodically whenever UX, traffic, providers, pricing, or business risk changes.*
