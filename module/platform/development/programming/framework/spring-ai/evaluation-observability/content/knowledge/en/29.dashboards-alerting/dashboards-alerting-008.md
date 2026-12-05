# Avoiding Alert Noise from Small Sample Sizes or Delayed Data

## 1. Why an Anomalous Ratio Alone Is Not Enough to Alert

An evaluation dashboard shows a 0% factuality pass rate over 5 minutes. Yet during that window only a single case was scored and it returned `FAIL`. If the system pages on-call immediately, a single sample can trigger a false incident.

Another scenario: an evaluator queue backs up by 10 minutes. The dashboard receives verdicts only after workers finish. If a quality alert evaluates a 5-minute processing-time window, it may see very few or zero cases and misinterpret that as quality spiking, dropping, or hitting zero.

Two common sources of noise:

- **Small sample size:** ratios swing wildly when the denominator is small; one event can shift a percentage by dozens of percentage points.
- **Delayed data:** an event happens in one window yet gets ingested or processed in a later window; a query ends up evaluating an incomplete cohort.

For reliable alerts, inspect every ratio alongside its numerator, denominator, uncertainty, data freshness, and pipeline completeness. When data is missing, the accurate state is usually "insufficient evidence" or "data delayed", not "service healthy".

This lesson belongs to the **Dashboards and Alerting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI applications with datasets, relevance and fact-checking criteria, and RAG/tool calling tests; while monitoring metrics, traces, cost, and latency to detect degradations across prompt, model, and pipeline versions.

After this lesson, you will be able to:

1. Recognize unstable ratios caused by small denominators.
2. Set minimum sample sizes and confidence rules for quality/error alerts.
3. Apply Wilson intervals and sample-size planning formulas.
4. Handle low-traffic routes via appropriate cohorts and synthetic checks.
5. Distinguish event time, processing time, and ingest time.
6. Design watermarks, grace periods, and late-arrival handling.
7. Monitor freshness, completeness, queue lag, and pending age.
8. Write PromQL/alert rules combining sample floors, no-data handling, and data freshness.
9. Separate quality regressions from evaluator/telemetry pipeline incidents.

## 2. Ratios Depend on Numerator and Denominator

A ratio typically takes the form:

\[
Rate = \frac{Numerator}{Denominator}
\]

Example factuality pass rate:

\[
PassRate = \frac{PASS}{PASS + FAIL}
\]

Outcomes `ERROR`, `INVALID`, `SKIPPED`, `NOT_APPLICABLE`, `INCONCLUSIVE`, and `PENDING` stay out of this denominator. They must be tracked via separate coverage and evaluator-health metrics.

The exact same 90% ratio can carry very different meanings:

| PASS | FAIL | Pass Rate | Interpretation |
|---:|---:|---:|---|
| 9 | 1 | 90% | Only 10 cases, high uncertainty |
| 90 | 10 | 90% | 100 cases |
| 900 | 100 | 90% | 1,000 cases, much tighter estimate |

Never display a ratio without counts. Panels should show `PASS`, `FAIL`, evaluated count, eligible/selected count, and the time window.

A request error ratio also needs eligible requests as its denominator. If only one request arrived in a window and failed, the error ratio is 100%, yet that does not automatically justify paging. If zero requests arrived, the ratio is undefined rather than 0%.

## 3. How Much Can One Event Shift a Ratio?

With a small denominator, a single event has outsized impact.

Suppose a cohort has 9 `PASS` and 1 `FAIL`. Pass rate is 90%. If the next case returns `PASS`:

\[
\frac{10}{11} \approx 90.9\%
\]

If the next case returns `FAIL`:

\[
\frac{9}{11} \approx 81.8\%
\]

Just one new case can swing the ratio by over 8 percentage points. When the denominator is 10,000, a single case rarely moves the needle noticeably.

This does not mean small cohorts should be ignored. One severe failing case may still warrant investigation. However, statistical trend alerts must distinguish between:
- A single event needing review.
- A cohort with enough evidence of a regression.
- A pipeline not producing enough data to conclude anything.

## 4. Minimum Sample Size: A Floor Before Evaluating Ratios

A straightforward safeguard is evaluating a ratio only once the denominator meets a minimum floor:

\[
N = PASS + FAIL
\]

For example, a quality alert may fire only when \(N \ge 200\) in a 24-hour window.

200 is only an illustration. No single number fits every application. Sample size depends on:
- Baseline pass/error rate.
- Minimum shift you need to detect.
- Desired confidence level.
- Traffic frequency.
- Cost of false positives versus false negatives.
- Number of cohorts monitored in parallel.

A minimum sample size guards against alerting on tiny samples; it does not by itself prove a ratio has degraded. Both sample-size formulas and the Wilson interval assume roughly independent observations and unbiased sampling. If many cases come from the same session, tenant, or conversation, observations may be correlated and the effective sample size is smaller than the raw case count. Once the sample reaches the floor, still evaluate against target, baseline, and uncertainty.

## 5. Planning Sample Size from Desired Margin of Error

For a proportion \(\hat p\), an approximate sample size formula for a desired margin of error \(e\) at a chosen confidence level is:

\[
n \approx \frac{z^2 p(1-p)}{e^2}
\]

Where:
- \(p\) is the expected rate from a baseline or pilot.
- \(z\) is the standard normal quantile, e.g., roughly 1.96 for 95%.
- \(e\) is the desired margin of error.

Example: baseline factuality pass rate is around 95%, and you want a margin of error near 2 percentage points at 95% confidence:

\[
n \approx
\frac{1.96^2 \times 0.95 \times 0.05}{0.02^2}
\approx 457
\]

This is a planning estimate, not an absolute guarantee. When sample sizes are small, rates sit near 0 or 1, or sampling is not independent, use better suited methods such as Wilson intervals, exact binomial intervals, or stratified designs.

If \(p\) is unknown, use \(p=0.5\) for the most conservative sample-size estimate of a binary proportion.

## 6. Wilson Confidence Interval for Proportions

The Wilson interval generally behaves far better than a simple normal approximation when the denominator is small or the proportion is near 0 or 1.

Given \(\hat p=x/n\) and z-score \(z\), the Wilson interval has center:

\[
Center =
\frac{\hat p + \frac{z^2}{2n}}
{1+\frac{z^2}{n}}
\]

And half-width:

\[
HalfWidth =
\frac{
z\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}
}{
1+\frac{z^2}{n}
}
\]

The confidence interval is:

\[
[Center-HalfWidth,\ Center+HalfWidth]
\]

For instance, 9/10 `PASS` yields a 90% point estimate with a wide interval. At 900/1,000 `PASS`, the point estimate stays 90% while the interval tightens considerably.

Dashboards can display:
- Point estimate.
- Lower confidence bound.
- Upper confidence bound.
- Numerator/denominator.
- Confidence level and method.

Do not simply print "90% ± 2%" unless the interval calculation and sampling assumptions are explicitly defined.

## 7. Using Confidence Bounds to Separate Regressions from Uncertainty

Suppose a quality SLO requires a factuality pass rate of at least 95%.

Consider three scenarios:

1. Point estimate 90%, interval 82–95%: evidence is not yet strong enough to confirm the true rate is below target.
2. Point estimate 90%, interval 87–93%: even the upper bound sits below 95%; there is clearer evidence of a regression.
3. Point estimate 97%, interval 96–98%: data supports concluding the cohort is above target.

For a minimum target \(T\), a conservative policy might define:
- **Page/release block:** upper confidence bound is below \(T\), with minimum sample and coverage satisfied.
- **Warning/review:** point estimate is below \(T\), yet the interval still overlaps \(T\).
- **No conclusion:** sample is too small or data is incomplete.

This is an example policy. Severity depends on risk appetite. A safety-critical criterion may require human review even when sample size is small.

For an error rate with an upper limit \(E\), strong evidence of a breach occurs when the lower confidence bound exceeds \(E\).

## 8. Why "0 Errors" on a Small Sample Does Not Mean Zero Risk

If 10 requests all succeed, the observed error rate is 0%. Yet that does not prove the true error rate is zero.

A commonly used rule of thumb is the "rule of three": when observing 0 failures across \(n\) independent events, the approximate 95% upper bound on error probability is:

\[
UpperBound \approx \frac{3}{n}
\]

Examples:
- 0 errors in 10 requests: upper bound near 30%.
- 0 errors in 100 requests: upper bound near 3%.
- 0 errors in 1,000 requests: upper bound near 0.3%.

This approximation assumes zero failures and independent observations. With session/tenant-correlated traffic or sampling bias, exercise extra caution.

Never turn zero errors on a tiny sample into a green "100% healthy" signal. Display sample size and an `insufficient data` status.

## 9. Minimum Sample Size by Cohort

Do not enforce one global minimum sample across every cohort when traffic and risk differ.

Examples:

| Cohort | Traffic | Handling |
|---|---:|---|
| Overall chat | High | Can apply a 500 cases/24h threshold |
| Vietnamese RAG | Medium | Monitor separately when samples suffice |
| Rare agent workflow | Low | Use longer windows or per-run reviews |
| Prompt candidate 1% canary | Very low | Run fixed offline dataset before expanding |
| Critical tool action | Very low yet high risk | Event-level safety alerts and human review |

These illustrative counts require tuning. Do not merge cohorts merely to reach a sample floor if they differ in behavior, rubric, or user promise.

You may aggregate small cohorts by route or model family at a higher tier if quality definitions match. Keep drill-down views intact so a degraded subgroup is never hidden.

## 10. Low Traffic: Longer Windows or Synthetic Checks?

On low-traffic routes, a 5-minute window rarely collects enough samples.

Options:

- Extend the window to 1 hour, 6 hours, or 24 hours.
- Aggregate pre-defined equivalent cohorts.
- Run periodic synthetic requests to check availability/latency.
- Run offline evaluation on a fixed dataset.
- Use human review for high-risk cases.
- Alert on data freshness rather than quality ratios until enough cases arrive.

A synthetic check tests serviceability on a controlled input. It does not represent live production traffic and must never be folded into the user-traffic quality denominator.

Separate synthetic metrics from production traffic via a bounded `source` or `traffic_type` label.

## 11. Do Not Use `for` as a Substitute for Minimum Sample Size

Prometheus `for` requires an expression to stay true continuously for a duration before transitioning to firing.

`for` helps filter short spikes, but it does not solve sample size:

- A single failed request can hold the error ratio at 100% across most of a query window; absence of new traffic does not immediately clear the ratio.
- A 90% pass rate from 10 cases can sit unchanged for hours.
- Delayed data can leave a query under-sampled even after `for` elapses.

Combine simultaneously:
- Minimum denominator.
- Confidence/threshold policy.
- `for` to dampen brief jitter.
- Data freshness and completeness checks.

Never lengthen `for` indefinitely to mask a query lacking a proper denominator guard.

## 12. PromQL: Alert Only When Evaluated Cases Are Sufficient

Assume the counter:

~~~text
app_ai_eval_cases_total{criterion,outcome,source,route}
~~~

Example point-estimate alert for factuality below 90%, only when at least 200 `PASS`/`FAIL` cases exist over 24 hours:

~~~promql
(
  sum by (route) (
    increase(app_ai_eval_cases_total{
      criterion="factuality",
      source="online_sampled",
      outcome="pass"
    }[24h])
  )
  /
  sum by (route) (
    increase(app_ai_eval_cases_total{
      criterion="factuality",
      source="online_sampled",
      outcome=~"pass|fail"
    }[24h])
  )
) < 0.90
and
sum by (route) (
  increase(app_ai_eval_cases_total{
    criterion="factuality",
    source="online_sampled",
    outcome=~"pass|fail"
  }[24h])
) >= 200
~~~

The set operator `and` retains series sharing the same label set on both sides. Because both sides aggregate `by (route)`, the sample check applies per route.

If the denominator is below 200, the expression suppresses the quality regression alert. Add a separate panel/alert for insufficient samples or low traffic if that requires action.

## 13. Why You Should Not Use `or vector(0)` on Every Query

Some dashboards append `or vector(0)` to avoid blank panels. That can work for an aggregate counter when absent truly means zero, yet it is dangerous for ratios and data pipelines.

Examples:
- Zero `PASS`/`FAIL` because no traffic arrived.
- Metrics have not been scraped yet.
- Evaluator is in an outage.
- Queue has not finished processing.
- A new label has not appeared after deployment.

Replacing all of those with zero causes viewers to confuse "no data" with "0% pass" or "0% error".

Rules:
- Event counts may show zero if a heartbeat/freshness signal proves the pipeline is alive.
- Ratios with zero denominator must render as N/A.
- Absent metrics require a dedicated data-availability alert.
- Never synthesize fake zeros just to make a dashboard look complete.

## 14. Event Time, Processing Time, and Ingest Time

Delayed data requires tracking three distinct timestamps:

| Timestamp | Meaning | Example |
|---|---|---|
| Event time | When the business event actually occurred | Model returned response at 10:02 |
| Processing time | When the worker processed the event | Evaluator finished scoring at 10:09 |
| Ingest time | When the event was written to telemetry/store | Collector received it at 10:10 |

An evaluation case can be generated at 10:02, scored at 10:09, and stored in analytics at 10:10.

If a dashboard groups by processing time, the case lands in the 10:09 window. If it reports by event time, the case belongs to the 10:02 window.

The two perspectives answer different questions:
- Event-time quality: what was the quality of traffic generated in a given period?
- Processing-time throughput: how many cases did the evaluator finish in a given period?
- Ingest-time freshness: how late is telemetry arriving at the observability system?

Never mix these three timestamps inside the same denominator.

## 15. Choosing the Right Timestamp for Each SLI

| Metric | Appropriate Timestamp |
|---|---|
| User request availability | Request terminal time or event time at serving boundary |
| Request latency | Request start/end timestamps |
| Evaluation quality on production traffic | Original request/event time |
| Judge throughput | Evaluation completion/processing time |
| Queue age | Current time minus enqueue time |
| Telemetry freshness | Ingest time minus event time |
| Cost ledger | Model operation/billing event time, plus `recorded_at` |

With async evaluation, if you want to know the factuality of traffic between 10:00 and 10:15, group by the original request timestamp, not when the judge finished.

In parallel, report evaluator throughput separately so you know whether the judge is keeping up with its backlog.

## 16. Watermarks and Allowed Lateness

In stream/batch processing, a watermark marks the event-time threshold up to which the system expects data to be mostly complete.

Example:
- Highest observed event time: 10:30.
- Out-of-orderness bound / watermark lag: 5 minutes.
- Watermark: 10:25.

The 10:00–10:15 window can emit initial results once the watermark passes 10:15. If `allowed lateness` is configured for 3 extra minutes, the pipeline continues accepting late events for that window until the watermark passes 10:18; only then is the window finalized per policy.

Terminology:
- **Window:** the event-time interval being aggregated.
- **Out-of-orderness bound:** assumption about how far events can arrive out of order; often subtracted from max observed event time to compute the watermark.
- **Allowed lateness:** duration the system continues accepting late events after the watermark passes window end; exact semantics depend on the stream processor.
- **Grace period:** extra application-defined wait before treating an operational result as stable enough to alert/report.
- **Watermark:** event-time progress marker used by the pipeline to decide when a window can complete.
- **Late event:** an event arriving after its window has already been emitted/finalized per policy.

A watermark does not guarantee zero late events remain. It is an operational policy based on lag distributions and the trade-off between freshness and completeness.

## 17. Designing Grace Periods from Measured Latency

Do not pick a grace period arbitrarily. Measure the distribution:

\[
EventDelay = IngestTime - EventTime
\]

Track P50, P95, P99, and max delay by source/route/region.

Synchronize clocks across producers, workers, and collectors using proper time synchronization. Negative `EventDelay` usually points to clock skew or malformed timestamps, not telemetry arriving before the event happened.

Example:
- P50: 3 seconds.
- P95: 20 seconds.
- P99: 90 seconds.
- Some batch evaluators can lag by 10 minutes.

If a quality alert evaluates every 5 minutes while the evaluator routinely takes 8 minutes, an event-time alert will repeatedly see incomplete cohorts.

You can choose a grace period near P99 or aligned with evaluation completion SLAs. However, overly long grace periods delay regression detection. Therefore separate:
- Provisional quality view: data available so far, marked `incomplete`.
- Finalized quality view: locked in only after the watermark/grace period.
- Pipeline lag alert: fires when processing delay exceeds target.

## 18. How Late-Arriving Data Should Update Aggregates

An event-time pipeline should support late arrivals:

1. Write immutable raw events with `event_time` and `ingest_time`.
2. Write evaluation results with `processed_at` and a reference to the original event.
3. Aggregate by event-time window.
4. Mark windows `provisional` prior to the watermark.
5. Once the watermark passes window end, emit a `finalized` snapshot.
6. If a late event is accepted post-finalization, update aggregates under an explicit correction policy.
7. Maintain an audit log recording which metrics were adjusted and when.

Never silently overwrite previously reported numbers without an audit trail. For release reports, store snapshots alongside the evaluation run ID and dataset version.

## 19. Prometheus Counters Reflect Recording Time

Prometheus counters are scraped at observation time. When a worker completes and increments a counter, the sample timestamp reflects processing/recording time, not the original event time retroactively.

Therefore:
- `app_ai_eval_cases_total` increments when the evaluator records a terminal outcome.
- That counter works well for measuring throughput and processing outcomes.
- It is insufficient on its own to construct event-time quality cohorts when cases experience heavy lag or reordering.

For event-time reporting, use:
- An evaluation/event store queried by `event_time`.
- A stream processor with watermark and late-event semantics.
- Periodic rollups versioned by event-time windows.

Prometheus remains well suited for monitoring processing throughput, queues, lag, and operational health.

## 20. Using Query Offsets When Lag Is Steady

If telemetry consistently lags by roughly 2 minutes, a query can inspect a window ending 2 minutes ago:

~~~promql
sum by (route) (
  increase(app_ai_eval_cases_total{
    criterion="factuality",
    outcome="pass",
    source="online_sampled"
  }[15m] offset 2m)
)
/
sum by (route) (
  increase(app_ai_eval_cases_total{
    criterion="factuality",
    outcome=~"pass|fail",
    source="online_sampled"
  }[15m] offset 2m)
)
~~~

This query evaluates a shifted processing/ingest-time window. It helps when scraped or remote-written samples keep their original timestamps yet reach Prometheus late, or when you want a processing-time window to settle before evaluating.

If the application counter increments only upon evaluator completion, the counter reflects processing time. `offset` cannot move those increments back to the request's original event time. To report quality by event-time windows, you need an event store or stream rollup with `event_time` and watermarks.

The trade-off is adding 2 minutes to alert detection latency. `offset` cannot fix unbounded lag, does not replace watermarks, and does not guarantee window completeness.

If lag fluctuates with queue backlogs, monitor lag and mark quality results `incomplete` whenever lag breaches threshold.

## 21. Freshness SLI for Telemetry

Freshness measures how late the newest data is arriving.

\[
FreshnessLag = IngestTime - EventTime
\]

Application/collector metrics might include:

~~~text
app_ai_telemetry_event_lag_seconds{source,stream}
app_ai_telemetry_latest_event_lag_seconds{source,stream}
app_ai_telemetry_last_success_timestamp_seconds{source,stream}
~~~

In this example, `event_lag_seconds` is a histogram showing the lag distribution; `latest_event_lag_seconds` is a gauge holding the lag of the newest received event per `source`/`stream`.

Example P95 lag query when the histogram is instrumented:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, source) (
    rate(app_ai_telemetry_event_lag_seconds_bucket[10m])
  )
)
~~~

Using the gauge of the latest successful ingest timestamp:

~~~promql
time() - app_ai_telemetry_last_success_timestamp_seconds
~~~

Freshness targets might be P95 lag under 60 seconds for serving telemetry and under 10 minutes for async evaluation. Tune thresholds to your actual pipeline.

Good freshness does not guarantee good completeness. Fresh events may stream in rapidly while one partition or source is silently dropping data.

## 22. Completeness and Coverage for Evaluation Data

For the evaluation pipeline, track:

- Eligible cases.
- Selected cases.
- Applicable cases.
- Terminal `PASS`/`FAIL`.
- `ERROR`/`INVALID`/`SKIPPED`/`INCONCLUSIVE`.
- Pending cases.
- Expected vs. received partitions/batches.
- Event-time watermark and late-arrival counts.

Completion coverage:

\[
Coverage =
\frac{PASS + FAIL}{SelectedApplicableCases}
\]

Coverage must be calculated over the same cohort and run/window. If the denominator has not stabilized due to delayed events, mark the status `provisional` instead of locking in the ratio.

A pipeline with high freshness and low coverage may be skipping many cases. A pipeline with high coverage and poor freshness may finish accurately yet too late for online alerting.

## 23. Monitoring Queue Lag and Oldest Pending Age

For async evaluators, add dedicated queue metrics:

~~~text
app_ai_eval_pending_cases{queue,source}
app_ai_eval_oldest_pending_age_seconds{queue}
app_ai_eval_queue_lag_seconds{queue}
app_ai_eval_processed_cases_total{queue,outcome}
~~~

Suggested queries:

~~~promql
sum by (queue) (app_ai_eval_pending_cases)
~~~

~~~promql
max by (queue) (app_ai_eval_oldest_pending_age_seconds)
~~~

~~~promql
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(app_ai_eval_queue_lag_seconds_bucket[10m])
  )
)
~~~

Rising pending count signals a growing backlog; oldest age reveals stuck tasks; queue lag measures processing delay. All three complement each other.

If the queue is empty while the upstream source stopped sending heartbeats, a pending gauge of zero can still mislead you. Pair queue metrics with source heartbeats or last-success timestamps.

## 24. PromQL: Minimum Sample and Freshness in the Same Alert

Example quality alert firing only when at least 200 cases exist and telemetry lag is under 2 minutes:

~~~promql
(
  (
    sum by (route) (
      increase(app_ai_eval_cases_total{
        criterion="factuality",
        source="online_sampled",
        outcome="pass"
      }[24h])
    )
    /
    sum by (route) (
      increase(app_ai_eval_cases_total{
        criterion="factuality",
        source="online_sampled",
        outcome=~"pass|fail"
      }[24h])
    )
  ) < 0.90
)
and
sum by (route) (
  increase(app_ai_eval_cases_total{
    criterion="factuality",
    source="online_sampled",
    outcome=~"pass|fail"
  }[24h])
) >= 200
and on()
(
  max by () (
    app_ai_telemetry_latest_event_lag_seconds{source="online_sampled"}
  )
  < 120
)
~~~

This example uses `and on()` to join a global freshness guard onto each route series. The lag gauge must be present, and `source`/`stream` labels must follow the contract. If the lag series is absent, the expression suppresses the quality alert; therefore configure a separate freshness/absence alert. If lag is tracked per route, keep `route` in the aggregation and join on `route` rather than using a global freshness check.

A freshness guard does not prove an entire event-time window is complete. Where lag varies widely, rely on watermarks/rollups or the event store to establish completeness.

## 25. Separate Alerts for Stale or Missing Telemetry

Missing quality samples can stem from low traffic or a broken pipeline. Separate the two cases.

Example alert when a telemetry source records no successful event for 5 minutes:

~~~yaml
groups:
  - name: spring-ai-telemetry
    rules:
      - alert: AiEvaluationTelemetryStale
        expr: |
          time() -
          app_ai_telemetry_last_success_timestamp_seconds{
            source="online_sampled"
          } > 300
        for: 2m
        labels:
          severity: warning
          team: ai-quality
        annotations:
          summary: "Online evaluation telemetry is stale"
          description: "Check evaluator workers, queue lag and telemetry export."
~~~

Example alert when the heartbeat metric disappears completely:

~~~yaml
- alert: AiEvaluationTelemetryMetricMissing
  expr: absent(app_ai_telemetry_last_success_timestamp_seconds{source="online_sampled"})
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Evaluation telemetry heartbeat is missing"
    description: "Verify scrape target, exporter and source pipeline."
~~~

`absent()` only detects when zero series match the selector. Across multiple sources or partitions, maintain an expected-source inventory or bounded per-source/partition heartbeat metrics to catch partial dropouts.

Note: `increase()` and `rate()` in Prometheus estimate growth from scraped samples in the range; `increase()` can return fractional values due to boundary extrapolation. Minimum count checks in alerts therefore serve as approximate guards. When you need exact integer denominators for evaluation run reports or release gates, query the evaluation store by event IDs/run ID.

Never treat stale telemetry as a 0% or 100% quality pass rate. It is a telemetry/pipeline health incident.

## 26. Alerting on Oldest Pending Age

Example when evaluator cases stay pending over 10 minutes:

~~~yaml
- alert: AiEvaluationOldestPendingTooHigh
  expr: max by (queue) (app_ai_eval_oldest_pending_age_seconds) > 600
  for: 5m
  labels:
    severity: warning
    team: ai-quality
  annotations:
    summary: "Evaluation cases are waiting too long"
    description: "Inspect queue consumers, provider latency and retry backlog."
~~~

600 seconds is an example. When zero cases are pending, the gauge needs clear semantics: emit zero while the queue is empty and keep the series scraped. If the metric vanishes on an empty queue, alerts must handle missing series explicitly.

Align the age alert with evaluation completion SLAs rather than an arbitrary number. Release gates may tolerate longer queues than online monitoring.

## 27. Late Arrivals and Backfills

Some data sources inherently arrive late in batches or replays:

- Human reviews entered hours later.
- Provider billing exports arriving the next day.
- Evaluation workers replaying events after an outage.
- Batch dataset imports.
- Trace exporters retrying after network disconnects.

Do not force the same freshness target onto all sources. Each source needs:
- Expected arrival cadence.
- Maximum acceptable lag.
- Completeness expectation.
- Late-arrival policy.
- Backfill window.
- Owner.

Backfills can alter historical aggregates. Record correction events or snapshot versions to explain why yesterday's report differs from today's.

Never re-increment live counters as if historical replays just occurred now. Use an event store with idempotency keys and a separate metric for backfill/replay throughput.

## 28. Idempotency for Late or Retried Events

An event can be delivered multiple times due to broker redeliveries or worker retries. Idempotency prevents double counting.

An event record might include:

~~~json
{
  "eventId": "eval-event-1042-final",
  "caseId": "case-1042",
  "evaluationRunId": "run-2026-11-27-01",
  "eventTime": "2026-11-27T10:02:00Z",
  "processedAt": "2026-11-27T10:09:00Z",
  "ingestedAt": "2026-11-27T10:10:00Z",
  "outcome": "FAIL",
  "source": "online_sampled",
  "eventVersion": 1
}
~~~

This schema is an illustrative application proposal. Use unique event IDs or composite idempotency keys matching your semantics. If a case undergoes adjudication and its verdict changes, emit a new event/version with a `supersedes` link; never overwrite history without an audit log.

Metric counters should update only after the event commits/is idempotently accepted. If a database commit succeeds while the metric update fails, use an outbox pattern or reconciliation to prevent undercounting.

## 29. Separating Quality Regressions from Evaluator Lag

An evaluation dashboard should separate these concerns:

| Section | Metrics | What to Do When Unhealthy? |
|---|---|---|
| Quality | `PASS`/`FAIL`, pass rate, score distribution | Review failed cases and prompts/models |
| Coverage | Selected, applicable, evaluated, skipped | Inspect policy and completeness |
| Evaluator health | Attempt errors, invalid output, latency | Check judge/provider |
| Pipeline freshness | Event lag, watermark age, last success | Check telemetry/workers |
| Queue | Pending count, oldest age, consumer lag | Add capacity or clear stuck jobs |
| Backfill | Late events, replay count, corrections | Reconcile aggregates and event IDs |

If quality pass rate falls while coverage, freshness, and judge health stay healthy, a content regression is much more likely.

If pass rate looks high while coverage is low, lag is high, or judge errors climb, do not declare quality healthy. Mark the quality signal `incomplete`.

## 30. Alertmanager Grouping and Inhibition to Reduce Noise

When multiple series breach together, Alertmanager can group alerts by service, route, criterion, or severity to reduce duplicate notifications.

Examples:
- Group by `alertname`, `service`, `route`.
- Never group by `trace_id` or `request_id`.
- Inhibit granular quality alerts when evaluator telemetry is stale for the same `source`/`route`.
- Keep the telemetry-stale alert firing so responders know why quality dashboards cannot be trusted.

Inhibition suppresses notifications for secondary alerts while a primary alert fires; it does not erase alert state. Keep matchers tight enough so they do not silence unrelated services or routes.

Never use inhibition to hide every alert during a shared provider outage if some alerts reflect distinct user impact.

Documentation: [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/).

## 31. Example Alert Policy by Data State

| State | Condition | Action |
|---|---|---|
| Healthy evidence | Sufficient samples, freshness met, coverage met, quality above target | Display results normally |
| Low sample | Denominator below minimum | Suppress quality regression alert; keep collecting |
| Quality warning | Point estimate below target, interval still overlaps target | Review cases and monitor |
| Confirmed quality regression | Confidence bound clears violation threshold with sufficient samples | Alert quality owner/release owner |
| Data stale | Lag exceeds freshness target | Alert telemetry/evaluator owner |
| Coverage low | Selected applicable cases lack valid verdicts | Inspect queues, skips, and judge errors |
| Source missing | Heartbeat or expected partition missing | Investigate scrape/export/source outage |
| Late correction | Backfill modifies historical aggregates | Log audit and bump report version |

This is a sample policy. High-risk criteria may still trigger human-review alerts on tiny samples. That differs from claiming statistical proof across an entire cohort.

## 32. Runbook When Quality Alerts Lack Samples

When a quality alert does not fire due to low samples or dashboards show N/A:

1. Verify live traffic for the route/cohort.
2. Check eligible and selected counts.
3. Check whether the sampling policy changed.
4. Check source heartbeats and last-success timestamps.
5. Check pending counts, oldest age, and queue lag.
6. Inspect event-time/processing-time delay distributions.
7. If low traffic is intentional, use a longer window or run synthetic checks for serving health.
8. For release candidates, run the fixed offline dataset instead of waiting for production traffic.
9. Display `insufficient evidence` status in dashboards/reports.
10. Never invent fake `PASS`/`FAIL` entries to fill gaps.

For high-risk tasks, conduct manual reviews per policy even when samples are small.

## 33. Runbook When Data Is Delayed

When a freshness alert fires:

1. Identify the affected source, stream, partition, and environment.
2. Compare event time, processing time, and ingest time.
3. Inspect queue depth, oldest message age, and consumer lag.
4. Check evaluator/provider latency, rate limits, and retries.
5. Check Collector/exporters, scrape targets, and storage ingestion.
6. Verify whether the affected window is `provisional` or `finalized`.
7. Check late-event counts and watermark progress.
8. If replaying/backfilling, use idempotent event IDs and audit corrections.
9. Reconcile aggregates once the backlog clears.
10. Clear the `incomplete` state only after freshness and completeness recover to target.

Never roll back a prompt solely because a quality dashboard is missing data from a slow evaluator. Verify signal trustworthiness first.

## 34. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Alerting on a 1/1 failure | Pages from tiny sample noise | Enforce minimum sample and confidence policy |
| Treating 0/10 as reliable zero error rate | Underestimates risk | Show confidence intervals and sample counts |
| Using `for` instead of minimum sample | Tiny samples still fire after `for` elapses | Pair with denominator guards |
| Turning zero denominator into 0% | No data looks healthy | Show N/A and add freshness alerts |
| Using processing time for traffic quality | Late cases land in wrong windows | Group by event time |
| Treating Prometheus counters as event-time stores | Cannot handle late arrivals accurately | Use event store/watermark rollups |
| Not measuring queue age | Stuck cases go unnoticed | Track oldest pending age |
| Overly long grace period | Slow regression detection | Measure lag distribution and set SLAs |
| Re-incrementing counters during backfills | Double-counts historical events | Use idempotency and correction events |
| Merging non-equivalent cohorts | Masks subgroup regressions | Aggregate only cohorts with matching semantics |
| Firing quality alerts on stale telemetry | False quality incidents | Separate data freshness from quality alerts |
| Using only a global heartbeat | Partition dropouts go hidden | Track heartbeats per source/partition |

## 35. Self-Check Exercises

### Exercise 1 — Small Sample Size

A cohort has 1 `PASS` and 1 `FAIL`. Pass rate is 50%. Should you page for a quality regression?

**Answer:** Not enough evidence for a cohort trend. Record both cases, review manually if high risk, and wait for sufficient samples per policy.

### Exercise 2 — Minimum Sample Floor

An alert requires at least 200 evaluated cases/24h. A cohort has 199 cases and a 70% pass rate. Will the quality alert fire?

**Answer:** No, under that rule. Dashboards should display `insufficient sample` and monitor coverage/traffic/freshness separately.

### Exercise 3 — Zero Failures

There are 0 failures across 20 requests. Can you conclude the error probability is zero?

**Answer:** No. The rule of three gives a 95% upper bound of roughly 3/20 = 15%.

### Exercise 4 — Delayed Data

A request happens at 10:02, the judge finishes at 10:09, and the event is ingested at 10:10. Which quality event-time window does it belong to?

**Answer:** The window containing 10:02. Processing throughput belongs to the window containing 10:09; ingest freshness is measured as 10:10 minus 10:02.

### Exercise 5 — Queue Backlog

Current quality pass rate is 98%, yet oldest pending age climbed to 20 minutes and coverage dropped to 50%. Can you report quality as passing?

**Answer:** No. Quality results are `incomplete`; investigate queue/evaluator lag instead of extrapolating from scored cases.

### Exercise 6 — Offset Query

Telemetry has a steady 2-minute delay. What does `[15m] offset 2m` accomplish and what is its trade-off?

**Answer:** It reads a window shifted back 2 minutes to reduce missing newly arriving data. The trade-off is a 2-minute delay in alert detection, and `offset` cannot handle fluctuating delays.

### Exercise 7 — Backfill

A worker replays 1,000 previously processed evaluation events. How do you prevent incrementing the terminal outcome counter an extra 1,000 times?

**Answer:** Use idempotent event IDs/unique constraints; emit metrics only for newly committed events. Track replay/correction metrics separately.

### Exercise 8 — Missing Partition

The global heartbeat still reports data, yet partition `region-b` has zero new events. What is needed?

**Answer:** Track heartbeats/last-success timestamps per bounded source and partition against an expected partition inventory instead of relying solely on a global heartbeat.

## 36. Pre-Alerting Checklist

- [ ] Every ratio panel shows numerator, denominator, and sample size?
- [ ] Quality denominator includes strictly `PASS + FAIL`?
- [ ] `ERROR`, `INVALID`, `SKIPPED`, `NOT_APPLICABLE`, and `PENDING` have dedicated panels?
- [ ] Minimum sample sizes align with baselines and risk?
- [ ] Confidence intervals or uncertainty policies are in place?
- [ ] Zero failures on small samples are not treated as zero risk?
- [ ] Low-traffic routes have longer windows or synthetic checks?
- [ ] Synthetic traffic is isolated from production quality cohorts?
- [ ] `for` is never substituted for minimum sample size?
- [ ] Zero denominators display N/A or no data?
- [ ] Event time, processing time, and ingest time are stored separately?
- [ ] Evaluation quality is grouped by event time?
- [ ] Processing throughput is measured by processing time?
- [ ] Watermarks/grace periods and late-arrival policies exist?
- [ ] Freshness, completeness, queue lag, and oldest pending age are monitored?
- [ ] Stale/missing telemetry has dedicated alerts?
- [ ] Backfills/replays enforce idempotency and audit corrections?
- [ ] Quality alerts fire only when data completeness meets policy?
- [ ] Runbooks exist for insufficient samples and delayed data?
- [ ] Alertmanager grouping/inhibition never hides independent user-impact alerts?

## 37. References

1. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vectors, `offset` modifier, and selectors.
2. [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `absent`, `time`, and histogram quantiles.
3. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels, and annotations.
4. [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/): grouping, routing, inhibition, and notifications.
5. [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): metric semantics and tracking failures/in-progress work.
6. [NIST/SEMATECH — e-Handbook of Statistical Methods](https://www.itl.nist.gov/div898/handbook/): confidence intervals and statistical methods.
7. [Brown, Cai, DasGupta — Interval Estimation for a Binomial Proportion](https://doi.org/10.1214/ss/1009213286): analysis of interval methods for binomial proportions.
8. [Apache Flink — Time and Order in Streams](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/): event time, processing time, watermarks, and late events.
9. [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): choosing alert windows and reducing alert noise.
10. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations and metrics for ChatClient/ChatModel.

*Sample thresholds, grace periods, lag targets, and PromQL queries in this lesson are illustrative examples. Calibrate them using each pipeline's traffic, event-delay distribution, risk profile, and SLAs. Whenever data is insufficient or incomplete, clearly surface `incomplete`/`insufficient evidence` instead of filling in zeros or declaring quality healthy.*
