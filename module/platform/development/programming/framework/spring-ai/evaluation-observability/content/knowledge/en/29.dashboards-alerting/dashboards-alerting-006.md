# Distinguishing Single-Request Failures from Cohort Regressions

## 1. One Isolated Failure Is Not a System-Wide Regression

A user submits a RAG question and receives HTTP 500. The trace shows the model call timed out. This is a failed request that needs investigation. However, from that single request alone, you cannot conclude the entire service is degrading.

Conversely, a dashboard might show a system-wide error rate of only 0.2% while one critical route or model family has jumped to 15% errors. System-wide aggregation can mask an impacted cohort.

Therefore, distinguish two layers of observation:

- **Request-level diagnosis:** investigating a specific request to find its root cause in traces, controlled logs, and event records.
- **Cohort-level monitoring:** detecting a group of requests degrading across a route, model, prompt version, release, region, or task type.

The two layers complement each other. Aggregate metrics tell you where to look; individual traces explain why a specific request failed. Do not use a single trace to declare a trend, and do not rely solely on an aggregate ratio to explain an individual request failure.

This lesson belongs to the **Dashboards and Alerting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality with datasets, relevance and fact-checking criteria, and testing RAG/tool calling; while measuring metrics, traces, cost, and latency to trace degradations across prompt, model, and pipeline versions.

After this lesson, you will be able to:

1. Distinguish single-request errors from regressions across a cohort.
2. Investigate individual requests using traces, spans, events, and execution versions.
3. Define cohorts with consistent denominators and bounded labels.
4. Analyze error rates, latency distributions, and quality scores by group.
5. Recognize the effects of traffic mix, sampling bias, and Simpson's paradox.
6. Choose baselines, minimum sample sizes, and ways to detect meaningful changes.
7. Use exemplars/traces to drill down from aggregate metrics to representative requests.
8. Design alerts and runbooks aligned with scope of impact.

## 2. Two Different Operational Questions

| Question | Scope | Primary Evidence | Action |
|---|---|---|---|
| Why did this request fail? | One request or one task | Trace, span events, exception class, request outcome | Debug and fix the specific cause |
| Is this cohort degrading? | A group of requests over a window | SLI, histogram, counts, baseline, and sample size | Alert, throttle rollout, roll back, or investigate systemically |
| Is only one customer affected? | One tenant or authorized workload | Support case, authorized trace, anonymized cohort | Handle within scope and check for broader impact |
| Did one quality case fail? | One evaluation case | Input, reference, response, judge verdict | Review case and evidence |
| Did factuality drop for a release? | Many cases in the same cohort | Evaluation run, pass rate, confidence interval | Block release or roll back candidate |

A failing request may be a random outlier, an edge-case input, a failed provider attempt that later succeeded via fallback, or the first sign of an outage. More evidence is required to tell them apart.

If a request involves safety, security, data loss, or irreversible side effects, a single event can still trigger an immediate incident. The "never page on one request" rule does not apply to every risk category.

## 3. What Should a Request-Level Record Store?

A record sufficient for request investigation should include structured operational fields:

| Field | Purpose |
|---|---|
| `request_id` | Look up the request in logs/event store |
| `trace_id` | Open the distributed trace |
| `route` / `feature` | Identify the user journey |
| `outcome` | Terminal outcome at the user boundary |
| `error_class` | Stable error classification |
| `started_at` / `duration` | Timestamp and duration |
| `release_version` | Application release version |
| `prompt_version` | Executed prompt version |
| `requested_model` / `response_model` | Requested model and actual model |
| `retriever`/`index_version` | Retrieval/index version |
| `tool_set_version` | Tool set and configuration |
| `evaluation_run`/`case` reference | Link to evaluation results if available |

This is a recommended application schema, not a default Spring AI payload.

Do not store raw prompts, completions, retrieved documents, or tool arguments in metric labels. If content is needed for investigation, store it in a system with proper access control, redaction, retention, and auditing. A trace ID should never become a Prometheus label because every request has a unique value.

## 4. Request-Level Trace: Following a Request's Path

A trace can show a request flowing across multiple components:

~~~text
HTTP POST /rag/answer
  └─ application.user-turn
      └─ ChatClient.call
          ├─ advisor.memory
          ├─ advisor.retrieval
          │   └─ VectorStore.similaritySearch
          ├─ ChatModel.call
          ├─ tool.searchPolicy
          └─ ChatModel.call
      └─ response.serialize
  └─ async.evaluation.enqueue
~~~

When a request is slow or fails, the trace helps answer:

- Which span consumed most of the time?
- Which model operation timed out or retried?
- Did retrieval return too much context or run slowly?
- Which tool failed, and did that failure fail the user request?
- Was a model fallback used?
- Did the request return to the user before evaluation ran?

A trace provides execution-level evidence. It does not by itself tell you the cohort's error rate. Link metrics to traces via exemplars or controlled log correlation.

## 5. Classifying Request Outcomes at the User Boundary

Record one terminal outcome per user request according to the endpoint contract.

Examples:

~~~text
good
bad_timeout
bad_server_error
bad_provider_failure
bad_tool_failure
bad_invalid_response
cancelled
rejected_invalid_input
rejected_unauthorized
~~~

You can normalize metric labels into `good`/`bad` while storing detailed `error_class` values in the event store. If `cancelled` or `rejected` requests are excluded from the SLI, document the exclusion policy explicitly and track them separately.

A request whose provider attempt failed yet succeeded via fallback can count as `good` at the user boundary. Diagnostic metrics must still record the provider failure and fallback count so an ailing dependency is not hidden.

Do not increment the user request failure counter on every model retry. A request with three model attempts and one successful fallback still produces a single user request outcome.

## 6. What Is a Cohort and Why Define It Clearly?

A cohort is a group of events sharing characteristics significant enough to compare. Examples:

- All RAG requests in one region.
- Requests running model family A.
- Requests using prompt version `v12`.
- Streaming requests on the `chat` route.
- Factuality evaluation cases from dataset version 4.

A cohort requires:

1. Clear membership rules.
2. The same event unit.
3. The same outcome definition.
4. The same time window.
5. Comparable denominators.
6. Sufficient sample size for interpretation.

Do not compare the error rate of model operations against the error rate of user requests. A model operation is an internal step inside a request; one request can trigger multiple model operations.

## 7. Choosing Useful Cohort Dimensions

Commonly useful dimensions for Spring AI:

| Dimension | Examples | Question |
|---|---|---|
| `route` | `chat`, `rag`, `agent` | Which route is affected? |
| `feature` | `support_chat`, `document_qa` | Which feature is degrading? |
| `model_family` | `model-small`, `model-large` | Which model family is failing? |
| `prompt_version` | `prompt-v12`, `prompt-v13` | Which prompt release caused a shift? |
| `app_release` | `2026.11.27-2` | Is it tied to a deployment? |
| `region` | `ap-southeast`, `eu-west` | Is there a regional failure? |
| `stream_mode` | `true`, `false` | Does streaming behave differently from sync? |
| `locale` | `vi`, `en`, `ja` | Which language is affected? |
| `task_type` | `answer`, `summarize`, `classify` | Which task type is degrading? |

Only use dimensions with bounded, controlled value sets. Never put request IDs, trace IDs, conversation IDs, user IDs, raw prompts, or document IDs into metric labels.

If you need per-tenant analysis, query the event store or an authorized support system rather than creating a Prometheus time series per tenant.

## 8. Measuring Errors by Cohort Instead of System-Wide Only

Assume the application-defined metric:

~~~text
app_ai_user_requests_total{route,outcome,eligible,model_family,prompt_version}
~~~

In the request SLI, `eligible=true` marks valid requests in the denominator; `outcome` is normalized to `good` or `bad`. Policy-excluded requests carry `eligible=false` or go to a separate metric. Detailed error classes are stored in events/logs/traces rather than spawning arbitrary outcome labels.

Bad request ratio by route:

~~~promql
sum by (route) (
  rate(app_ai_user_requests_total{outcome="bad",eligible="true"}[5m])
)
/
sum by (route) (
  rate(app_ai_user_requests_total{eligible="true"}[5m])
)
~~~

Bad request ratio by model family:

~~~promql
sum by (model_family) (
  rate(app_ai_user_requests_total{outcome="bad",eligible="true"}[5m])
)
/
sum by (model_family) (
  rate(app_ai_user_requests_total{eligible="true"}[5m])
)
~~~

Bad request ratio by prompt version:

~~~promql
sum by (prompt_version) (
  rate(app_ai_user_requests_total{outcome="bad",eligible="true"}[15m])
)
/
sum by (prompt_version) (
  rate(app_ai_user_requests_total{eligible="true"}[15m])
)
~~~

These queries assume the metric increments once per terminal user request and each request maps to one route/model/prompt cohort. If a request makes multiple model calls, `model_family` on the user-request metric should represent the policy model or final model by a consistent rule; to analyze individual model attempts, use a separate metric at the model-operation boundary.

## 9. Inspecting Both Ratios and Counts

An error rate alone does not convey absolute scale.

Example:

| Cohort | Requests | Bad Requests | Error Rate |
|---|---:|---:|---:|
| Route A | 100 | 10 | 10% |
| Route B | 100,000 | 500 | 0.5% |

Route A has a higher percentage, but Route B produces far more bad requests. Priority depends on impact, severity, and remediation effort—not simply sorting by error rate.

Dashboards should show at least:

- Total requests.
- Good requests.
- Bad requests.
- Error ratio.
- Bad request count in the window.
- Cohort share of total traffic.

If a cohort has 1 bad request out of 2 requests, the error rate is 50% on a tiny sample. If a cohort has 10,000 bad out of 100,000, the rate is 10% with massive impact.

## 10. Single-Request Latency vs. Cohort Latency

Request-level latency tells you how long one specific request took and which span consumed the time. Cohort-level latency describes the distribution across many requests.

Do not average per-instance or per-route P95s to obtain a system-wide P95. With histogram buckets, aggregate bucket rates first and then compute the quantile.

P95 by route:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(app_ai_request_duration_seconds_bucket{eligible="true"}[5m])
  )
)
~~~

P99 by model family:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, model_family) (
    rate(app_ai_request_duration_seconds_bucket{eligible="true"}[5m])
  )
)
~~~

The P99-by-model-family query assumes the request-level histogram carries `model_family` under the same attribution rule as the user-request metric. If a request invokes multiple models without one clear representative model, monitor a dedicated model-operation histogram instead of tagging the whole request with an arbitrary model.

Histograms must be enabled with appropriate bucket boundaries. If buckets lack a critical SLO boundary, reconfigure the histogram or measure the good-event ratio directly.

## 11. One Slow Request Does Not Mean P95 Degraded

P95 is the value below which roughly 95% of observations fall during the measurement window. A single 60-second request can be an outlier in a cohort of thousands of requests; it merits investigation, yet may barely move P95.

Conversely, many requests rising from 1 second to 3 seconds can noticeably lift P95 even if zero requests time out.

Use both views:

- Request trace: find the root cause of an outlier.
- Histogram/percentile: verify whether the cohort's tail latency shifted.

P95 and P99 also require sufficient samples. Under very low traffic, percentiles swing wildly or become meaningless.

## 12. Comparing Component Latency Against User Latency

A request may consist of:

~~~text
Total user latency
  = authentication
  + advisor chain
  + VectorStore
  + model operation(s)
  + tool execution(s)
  + serialization/network
~~~

Components may execute sequentially or in parallel; the formula above is purely a conceptual decomposition.

Spring AI provides observations for ChatClient, ChatModel, tools, and VectorStore. ChatClient operation duration shows the invocation; model operation duration shows the provider; traces reveal the sequence and duration of each span.

If user latency rises while model latency stays flat, check retrieval, tools, advisors, queues, or response serialization. If model latency rises for one provider/model family, check quotas, network, token sizes, retries, and provider status.

## 13. Single-Case Quality vs. Cohort Quality

An evaluation case can be inspected individually:

- Query and expected answer.
- Actual response.
- Retrieved context/reference.
- Criterion and rubric.
- Judge verdict, score, and evidence.
- Human review, if available.

Cohort quality aggregates many cases sharing the same criterion and comparison conditions:

\[
PassRate_{cohort} =
\frac{PASS_{cohort}}
{PASS_{cohort} + FAIL_{cohort}}
\]

`ERROR`, `INVALID`, `SKIPPED`, `NOT_APPLICABLE`, `INCONCLUSIVE`, and `PENDING` must stay out of the pass-rate denominator. They must appear in coverage and evaluator-health panels.

One failing case indicates at least one failure worth reviewing. Declare a quality regression only when the cohort rate or distribution shifts with a sufficient sample size.

## 14. Cohort Quality by Prompt and Model Version

Example metric:

~~~text
app_ai_eval_cases_total{criterion,outcome,source,prompt_version,model_family}
~~~

Factuality pass rate by prompt version:

~~~promql
sum by (prompt_version) (
  increase(app_ai_eval_cases_total{
    criterion="factuality",
    outcome="pass",
    source="offline"
  }[24h])
)
/
sum by (prompt_version) (
  increase(app_ai_eval_cases_total{
    criterion="factuality",
    outcome=~"pass|fail",
    source="offline"
  }[24h])
)
~~~

Comparing prompt versions is meaningful only when dataset, criterion, rubric, judge model, and sampling policy match. If one version runs on a different dataset, pass-rate differences may simply reflect cohort composition.

For release gates, run candidate and baseline on the exact same case set, save run IDs, and analyze paired outcomes.

## 15. Traffic Mix Can Shift Aggregate Rates

A system-wide rate depends on both each cohort's quality and each cohort's share of traffic.

Example:

| Period | Simple Requests | Simple Pass Rate | Complex Requests | Complex Pass Rate | Overall Pass Rate |
|---|---:|---:|---:|---:|---:|
| A | 900 | 99% | 100 | 80% | 97.1% |
| B | 100 | 99% | 900 | 81% | 82.8% |

The simple group's pass rate stayed flat; the complex group even improved from 80% to 81%. Yet overall pass rate plunged because traffic shifted from simple to complex requests.

This is an example of **Simpson's paradox**: an aggregate trend can diverge from per-group trends when cohort proportions change.

When overall dashboards shift unexpectedly:

1. Check traffic shares by route/task complexity/model.
2. Compare rates within each cohort.
3. Compare mix distributions between the two periods.
4. If needed, standardize against a fixed traffic mix.
5. Conclude a regression only after controlling for composition.

Never rely solely on an aggregate rate to judge a prompt or model.

## 16. Standardizing by Traffic Mix

You can compute a weighted pass rate using fixed cohort weights:

\[
StandardizedPassRate =
\sum_{i=1}^{k} w_i \times PassRate_i
\]

Where:

- \(PassRate_i\) is the pass rate of cohort *i*.
- \(w_i\) is a fixed weight, with weights summing to 1.
- The exact same weight vector is applied across all compared versions.

For instance, use baseline shares: 70% simple requests and 30% complex requests. When evaluating release B, still apply 70/30 instead of the live 10/90 traffic mix.

Standardization isolates composition shifts from quality changes inside each cohort. It does not replace reporting the raw production mix, because a traffic mix shift can itself be an important product signal.

## 17. Choosing a Baseline to Detect Regressions

A useful baseline shares comparable conditions:

- Same route or cohort.
- Same outcome contract.
- Same time-of-day/day-of-week if traffic is seasonal.
- Same sampling policy.
- Same metric instrumentation.
- Explicit prompt/model/rubric/release versions.

Common baseline options:

| Baseline | When Suitable | Limitation |
|---|---|---|
| Previous release | Comparing candidate against prior version | Traffic mix may shift |
| Same weekday/hour last week | Workloads with weekly seasonality | Anomalous events can skew the baseline |
| Rolling 7/28 days | Trend tracking | Can dilute sudden recent regressions |
| Fixed golden dataset | Comparing release quality | Does not fully represent production |
| Control cohort/canary | Comparing candidate and control simultaneously | Requires balanced traffic splitting |

Never pick a baseline after seeing results just to make a regression disappear. Baseline rules must be defined upfront.

## 18. Comparing Candidate and Control in a Canary

One reliable way to catch regressions is running candidate and control side-by-side on equivalent traffic.

Example:

- Control: prompt `v12`, model family A.
- Candidate: prompt `v13`, model family A.
- Same route, region, sampling policy, and task type.
- Traffic split randomly or via controlled rollout rules.

Compare:
- Request error ratio.
- P95/P99 latency.
- Factuality/relevance pass rates.
- Completion coverage and judge error rate.
- Cost per successful task.

If traffic is split by tenant or user, check whether the two groups are balanced in locale, task complexity, and route. A small canary can accidentally draw a different traffic mix from control.

Do not declare the candidate better from raw counts when the candidate receives far fewer requests. Compare ratios, sample sizes, and uncertainty.

## 19. Minimum Sample Size and Uncertainty

A 9/10 (90%) ratio is far less certain than 900/1,000 (90%). Dashboards must show both numerator and denominator.

For a proportion \(\hat p = x/n\), a confidence interval conveys sampling uncertainty. The Wilson interval is typically preferable to a simple normal approximation when *n* is small or *p* is near 0 or 1.

Wilson formula with z-score:

\[
\frac{
\hat p + \frac{z^2}{2n}
\pm
z\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}
}{
1+\frac{z^2}{n}
}
\]

For a 95% confidence level, *z* is commonly approximated as 1.96.

Do not apply one fixed sample floor to every metric. A 1% error rate and P99 latency require different data volumes. Choose minimum samples based on the regression magnitude you want to detect, the baseline, and acceptable false-alarm cost.

## 20. Avoiding False Conclusions from Many Small Comparisons

If a dashboard slices across 20 routes, 10 models, 8 prompt versions, and 5 regions, it creates huge numbers of cohorts. A few cohorts may look bad purely by chance even when nothing changed.

When checking many cohorts simultaneously:

- Prioritize cohorts pre-designated as critical.
- Show sample sizes and confidence intervals.
- Inspect absolute impact, not just p-values.
- Apply multiple-comparison corrections in formal statistical analyses.
- Confirm findings in a subsequent window or fresh canary.
- Do not page for every tiny cohort with a single error.

Dashboards are for spotting signals; production changes require evidence and context.

## 21. Using Control Charts to Spot Process Shifts

When a metric fluctuates naturally, a static threshold can trigger many false alarms.

You can use:
- **p-chart:** monitors error/pass proportions as sample size varies.
- **EWMA:** smooths short-term noise and catches small sustained shifts.
- **CUSUM:** accumulates deviations to detect persistent drift.
- **Seasonal baseline:** compares against the same hour/day of the week.

In a p-chart, control limits depend on the baseline rate and sample size. As *n* changes, upper/lower control limits adjust accordingly. Control limits describe statistical process variation; they are not automatically product SLOs. A process can sit inside control limits and still breach an SLO.

Use SLOs to define what is acceptable; use control charts to spot unusual shifts in process behavior.

## 22. Measuring Error Ratio Over Time and Cohort

Error rate by route over 15 minutes:

~~~promql
sum by (route) (
  rate(app_ai_user_requests_total{outcome="bad",eligible="true"}[15m])
)
/
sum by (route) (
  rate(app_ai_user_requests_total{eligible="true"}[15m])
)
~~~

Bad requests by route over 15 minutes:

~~~promql
sum by (route) (
  increase(app_ai_user_requests_total{outcome="bad",eligible="true"}[15m])
)
~~~

Both queries should be viewed alongside total request rate. A route with a high error ratio on only 2 requests needs a different response from a route with thousands of failures.

If zero requests arrived in the window, the ratio is undefined. Display no data instead of 0%.

## 23. Comparing Error Ratio Against a Same-Time Baseline

Example comparing the current 15-minute error ratio with the same window one week ago:

~~~promql
(
  sum by (route) (
    rate(app_ai_user_requests_total{outcome="bad",eligible="true"}[15m])
  )
  /
  sum by (route) (
    rate(app_ai_user_requests_total{eligible="true"}[15m])
  )
)
/
(
  sum by (route) (
    rate(app_ai_user_requests_total{outcome="bad",eligible="true"}[15m] offset 7d)
  )
  /
  sum by (route) (
    rate(app_ai_user_requests_total{eligible="true"}[15m] offset 7d)
  )
)
~~~

A result above 1 means current error ratio exceeds the same-time baseline; below 1 means it is lower.

This query is meaningful only if route, instrumentation, and traffic patterns remain comparable. If the baseline had zero errors or zero traffic, division is undefined. In production, build recording rules, handle no-data cases, and use sufficiently stable baseline windows.

This is a diagnostic signal, not an automatic alert. Combine it with absolute error ratios, traffic floors, and impact.

## 24. Separating Technical Failures from Quality Failures by Cohort

A request may finish HTTP cleanly yet fail answer quality. Another request may time out before producing a response and never undergo factuality evaluation.

Maintain two outcome domains:

| Domain | Examples | SLI |
|---|---|---|
| Serving outcome | `good`, `timeout`, `provider failure`, `tool failure` | Availability/error ratio |
| Evaluation outcome | `pass`, `fail`, `error`, `invalid`, `skipped`, `inconclusive` | Quality, judge health, coverage |

Never fold evaluator `ERROR` into generator `FAIL`. Never treat an evaluation pass as proof that request latency/availability passed. The two domains can link via task/case references in the event store.

When a quality cohort degrades while serving SLIs remain steady, investigate prompts, context, model behavior, retrieval relevance, and rubrics. When serving SLIs degrade while quality pass rate holds steady, inspect timeouts, retries, and coverage, since only scored responses enter the quality sample.

## 25. Exemplars: Jumping from Metrics to Representative Traces

Prometheus exemplars attach a trace reference to a histogram/counter observation without turning trace IDs into standard metric labels.

Conceptual example:

~~~text
app_ai_request_duration_seconds_bucket
  observation: 8.7 seconds
  exemplar:
    trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
~~~

When P95 climbs, on-call responders can open an exemplar to inspect a representative trace. That trace clarifies one execution, though it is not statistical proof for the whole cohort.

If exemplars are not yet supported in your pipeline, use log correlation with `trace_id` and `request_id`. Keep trace sampling sufficient to retain representative error and tail-latency traces; random head sampling can miss rare failures.

Tail-based sampling can prioritize keeping error or high-latency traces, at the cost of memory, compute, and sampling configuration. Either way, metrics must still record all eligible events per contract.

## 26. Trace Sampling Differs from Evaluation Sampling

The two sampling mechanisms serve different purposes:

- **Trace sampling:** reduces stored telemetry volume; can prioritize error/slow traces.
- **Evaluation sampling:** selects a subset of responses for quality scoring; directly shapes the cohort used for pass rates.

Do not infer evaluation coverage from trace sampling. A request without a stored trace can still be evaluated; a request with a trace does not mean an evaluator scored it.

If evaluation sampling is non-random, pass rates can be biased. Document the sampling policy, cohort, and selection rate for accurate interpretation.

## 27. Distinguishing Single Errors, Cohort Degradation, and Dependency Incidents

| Signal | Likely Cause | Next Step |
|---|---|---|
| One request fails, cohort stable | Edge-case input or outlier | Open trace and classify cause |
| Many requests on one route fail | Route/pipeline regression | Compare release, advisors, retrieval, and traffic |
| Multiple routes using one provider fail | Provider/dependency incident | Check provider, quotas, and network |
| Only new prompt version drops in quality | Prompt regression | Compare failed cases on the same dataset |
| P95 rises across all models, VectorStore flat | Shared infrastructure or network | Check queues, connection pools, and runtime |
| Judge errors climb, serving steady | Evaluation pipeline incident | Check judge provider, retries, and queues |
| Aggregate pass rate drops while cohort rates hold | Traffic mix shift | Standardize by cohort weights |
| Small cohort shows 100% errors on 1 case | Tiny sample | Inspect case; do not declare cohort trend |

These patterns guide investigation; they are not automatic verdicts. Cross-check traces and cohort data before acting.

## 28. Alerting by Scope and Impact

Request-level alerts and cohort-level alerts should behave differently.

| Alert | Trigger | Routing |
|---|---|---|
| Critical single event | Security, data loss, unsafe side effect, or business invariant breach | Immediate incident per policy |
| Cohort error ratio | High error rate, sufficient traffic, sustained duration | On-call via service owner |
| Model-specific degradation | One model family sees rising timeouts/429s/latency | Model/provider owner |
| Prompt quality regression | Quality pass rate drops on sufficiently sampled cohort | Release owner / quality owner |
| Evaluation pipeline degradation | Judge errors rise or coverage drops | Evaluation pipeline owner |
| Outlier request | One very slow request without systemic signals | Trace review or support workflow |

Do not page on a single slow request absent severe risk. However, never subject security incidents or hazardous actions to ordinary percentile rules.

## 29. Prometheus Alert for Cohort Error Rate

Example alert when a route has an error ratio over 5%, at least 100 requests in 5 minutes, sustained for 5 minutes:

~~~yaml
groups:
  - name: spring-ai-cohort-health
    rules:
      - alert: AiRouteErrorRatioHigh
        expr: |
          (
            sum by (route) (
              rate(app_ai_user_requests_total{outcome="bad",eligible="true"}[5m])
            )
            /
            sum by (route) (
              rate(app_ai_user_requests_total{eligible="true"}[5m])
            )
          ) > 0.05
          and
          sum by (route) (
            increase(app_ai_user_requests_total{eligible="true"}[5m])
          ) >= 100
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "AI request errors are elevated for a route"
          description: "Inspect route cohort, release, model family and representative traces."
~~~

The 5%, 100-request, and 5-minute thresholds are examples. Tune them to your SLO, traffic, and impact severity. For low-traffic routes, use synthetic checks or longer windows.

## 30. Alerting on Quality Cohorts by Prompt Version and Model Family

Example alert when factuality drops below 90% for a `prompt_version`/`model_family` pair, with at least 200 evaluated cases:

~~~yaml
groups:
  - name: spring-ai-quality-cohort
    rules:
      - alert: AiPromptFactualityRegression
        expr: |
          (
            sum by (prompt_version, model_family) (
              increase(app_ai_eval_cases_total{
                criterion="factuality",
                outcome="pass",
                source="online_sampled"
              }[24h])
            )
            /
            sum by (prompt_version, model_family) (
              increase(app_ai_eval_cases_total{
                criterion="factuality",
                outcome=~"pass|fail",
                source="online_sampled"
              }[24h])
            )
          ) < 0.90
          and
          sum by (prompt_version, model_family) (
            increase(app_ai_eval_cases_total{
              criterion="factuality",
              outcome=~"pass|fail",
              source="online_sampled"
            }[24h])
          ) >= 200
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Factuality is below target for a prompt cohort"
          description: "Compare the candidate with control on the same dataset and judge rubric."
~~~

Do not lump multiple prompt versions together if the goal is catching which version caused a regression. Simultaneously monitor coverage and judge errors for the same `source`/`criterion`. For offline release gates, use run reports on a fixed dataset rather than rolling windows.

## 31. Investigating a Specific Request

When given a `request_id` or `trace_id`:

1. Verify access authorization and locate the request record.
2. Check the terminal outcome at the user boundary.
3. Open the trace and identify the first slow or failing span.
4. Inspect error class, provider status, retries, and fallbacks.
5. Check route, feature, release, prompt version, and actual model.
6. Inspect retrieval query/result metadata and tool execution status if authorized.
7. Compare the request against its cohort for the same route/version/time window.
8. Determine whether this is an isolated outlier, reproducible bug, or part of a broader degradation.
9. Document root cause and remediation action.
10. If a recurring pattern emerges, create a cohort query/alert to monitor it.

Do not paste raw user content into incident channels without authorization and redaction. Trace IDs and request IDs are lookup keys, not metric dimensions.

## 32. Investigating a Degrading Cohort

When dashboards indicate a cohort is degrading:

1. Verify the denominator, total count, and bad count.
2. Compare against a baseline sharing the same route, seasonality, and sampling policy.
3. Slice by model family, prompt version, release, region, and task type.
4. Check for traffic mix shifts and Simpson's paradox.
5. Inspect latency histograms, error classes, retries, and fallback rates.
6. For quality, inspect `PASS`/`FAIL`, coverage, judge errors, and human calibration.
7. Open representative exemplars/traces in the tail or failed cases.
8. Compare candidate vs. control or re-run the fixed evaluation dataset.
9. Distinguish dependency incidents from application regressions.
10. Decide on rollback, canary pause, provider fallback, or code/prompt fix.

Do not start by raising timeouts or retries before understanding the root cause. Retries can amplify load and mask provider degradation.

## 33. Recommended Dashboard

A dashboard separating request-level and cohort-level signals should include these rows:

| Row | Panels | Used For |
|---|---|---|
| Global overview | Total requests, good/bad ratio, P95/P99 | Overall health check |
| Cohort breakdown | Error ratio/count by route/model/prompt/release | Identifying affected cohorts |
| Traffic mix | Share by route/task/locale/model | Spotting composition shifts |
| Latency | Histogram, P95/P99, slow request count | Separating outliers from tail degradation |
| Quality | `PASS`/`FAIL`, pass rate, coverage by criterion/version | Tracking quality regressions |
| Evaluator health | Attempt errors, judge latency, pending queue | Ensuring scores are reliable |
| Dependency | Provider 429/5xx, VectorStore/tool failures | Identifying shared dependencies |
| Trace exemplars | Links to representative slow/error traces | Investigating specific executions |
| Release comparison | Control vs. candidate, prompt/model versions | Evaluating rollouts |

Every ratio should show numerator, denominator, time window, and sample size. When no samples exist, show no data.

## 34. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using one trace to declare system failure | Overreacting to an outlier | Check cohort SLIs and sample sizes |
| Viewing only aggregates | Masks degraded cohorts | Break down by route/model/version |
| Viewing only error ratios | Hides absolute impact | Show bad counts and traffic volume |
| Comparing cohorts with different denominators | Non-comparable rates | Standardize event units and eligible sets |
| Ignoring traffic mix | Mistakes composition shifts for regressions | Stratify/standardize cohorts |
| Averaging per-instance P95s | Mathematically wrong quantiles | Aggregate histogram buckets first |
| Using trace IDs as metric labels | Cardinality explosion | Use exemplars or log correlation |
| Computing request SLIs from sampled traces | Misses unsampled requests | Emit metrics across all eligible events |
| Counting model retries as user requests | Corrupts request outcomes | Separate attempt and request boundaries |
| Folding evaluator errors into answer fails | Corrupts quality scores | Separate serving and evaluation outcomes |
| Alerting on tiny cohorts | False positives | Enforce minimum samples and confidence |
| Comparing prompt versions on different datasets | Unfair comparisons | Use fixed datasets and paired evaluation |

## 35. Self-Check Exercises

### Exercise 1 — One Request Timeout

One RAG request times out on a model call. The cohort has 5,000 requests in 15 minutes and only that one request failed. Can you conclude the whole cohort is degrading?

**Answer:** Not yet. Inspect that request's trace, error ratio/count, and cohort baseline. One failure still deserves recording, but is not enough evidence of systemic degradation.

### Exercise 2 — Error Ratio vs. Impact

Route A has 10 errors out of 100 requests; Route B has 500 errors out of 100,000 requests. Which route has the higher error ratio and which has more bad requests?

**Answer:** Route A has a 10% error ratio, higher than Route B's 0.5%. Route B has 500 bad requests, more than Route A's 10. Evaluate both rate and impact.

### Exercise 3 — P95 and Outliers

One request takes 60 seconds while the remaining 999 requests finish under 2 seconds. Does that force P95 above 2 seconds?

**Answer:** No. A single outlier may not shift P95 noticeably. The trace still warrants individual investigation.

### Exercise 4 — Simpson's Paradox

Each cohort's pass rate stays constant, yet the aggregate pass rate drops after traffic shifts toward harder requests. Is this a prompt regression?

**Answer:** Not yet. Compare pass rates within each cohort and standardize against a fixed traffic mix before concluding.

### Exercise 5 — New Prompt Version

Prompt `v13` scores 88% factuality on 100 cases, while prompt `v12` scored 94% on 2,000 cases from a different dataset. Can you conclude `v13` is worse?

**Answer:** Insufficient evidence. Run both versions on the same fixed dataset, rubric, and judge version; inspect sample sizes and uncertainty.

### Exercise 6 — Trace Sampling

Only 10% of traces are stored, whereas the request error counter records 100% of requests. Which source should be used to compute error rate?

**Answer:** Use the complete request counter, not sampled traces. Trace sampling supports debugging, not SLI calculation.

### Exercise 7 — High Quality, Low Coverage

Pass rate is 99%, yet completion coverage is only 20%. Can you report production quality as 99%?

**Answer:** No. Only 20% of applicable selected cases have valid verdicts. Mark quality data incomplete and investigate evaluator/queue/sampling issues.

### Exercise 8 — Provider Incident

Three routes simultaneously see rising model timeouts on the same provider, while VectorStore latency stays flat. Where should you look first?

**Answer:** Check provider status, quotas, HTTP client/network, 429/5xx responses, concurrency, and fallbacks. This points to a shared dependency degradation.

## 36. Pre-Launch Checklist Before Concluding Regressions from Dashboards

- [ ] Request outcomes recorded once at the user boundary?
- [ ] Model attempts and user requests measured separately?
- [ ] Request records linkable to traces?
- [ ] Cohort dimensions have clear membership and bounded cardinality?
- [ ] Every ratio displays numerator, denominator, and sample size?
- [ ] Both bad counts and error ratios are visible?
- [ ] Latency is inspected with histograms/percentiles?
- [ ] Cohorts are compared against seasonality-matched baselines?
- [ ] Traffic mix is checked before declaring regressions?
- [ ] Fixed datasets or control cohorts exist for comparing prompts/models?
- [ ] Quality pass rates are paired with completion coverage and judge health?
- [ ] Trace sampling is never substituted for request metrics?
- [ ] Exemplars/trace links do not create high-cardinality labels?
- [ ] Alerts include minimum samples, impact thresholds, and owners?
- [ ] Separate investigation playbooks exist for request-level and cohort-level issues?
- [ ] Immediate escalation exceptions exist for security/data-loss/safety incidents?

## 37. References

1. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient, ChatModel, tool, and VectorStore observations.
2. [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): Evaluator API and built-in evaluators.
3. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram aggregation and quantile calculation.
4. [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): counters, labels, request failures, and latency.
5. [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, trace context, and distributed execution analysis.
6. [OpenTelemetry — Exemplars](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): linking metric observations to trace context.
7. [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): symptoms, aggregate metrics, and designing useful monitoring.

*Metric names, labels, cohort rules, and thresholds in this lesson are illustrative application-defined examples. Before concluding a regression, confirm event boundaries, denominators, traffic mix, sampling policy, sample size, and baseline. Use traces to explain a specific execution; use metrics and evaluation cohorts to determine the scope of impact.*
