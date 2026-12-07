# Measuring Volume, Data Quality, and Effectiveness After Changes

A sampling or retention change is only meaningful if it helps operations teams use data more efficiently while still investigating critical scenarios. A chart showing trace volume dropping is not enough to prove a change succeeded. Traffic might have dropped naturally, a service might have stopped sending data, or a new filter might have dropped the exact spans needed when an incident hits.

This lesson guides building measurement practices for Datadog APM after changing ingestion sampling or retention filters. The goal is connecting three parts: ingested and indexed data volume, quality of remaining evidence, and impact on investigations and usage. Thresholds, figures, and attributes in the examples are lesson assumptions, not product defaults or universal standards.

## 1. Define success before changing configuration

Write a verifiable hypothesis instead of simply setting a goal to "reduce traces." For example:

> For production checkout traffic with an equivalent endpoint mix, reduce ingested bytes per request and indexed spans per request while still retrieving final-error cases, high-latency cases, and the defined reconciliation flow.

Then split into three evaluation groups:

| Evaluation group | Question to answer | Example evidence |
| --- | --- | --- |
| Volume | At which layer did data drop, and by how much after normalization? | Ingested bytes/request, indexed spans/request |
| Quality | Do cases needing investigation still have accurate and sufficient data? | Fixture query results, attributes, trace links |
| Effectiveness | With the new usage level, can the team complete investigations? | Investigation success rate, time to first evidence, usage trends |

A quality condition can outweigh a volume-reduction target. If the team requires rare payment errors to be investigable, extra indexed-volume savings do not compensate for losing all evidence for that error group.

Explicitly record who signs off on results: service owners confirm investigation questions, the platform team confirms pipeline and usage, and operations responders confirm data findability. Do not let a single aggregate chart stand in for all three perspectives.

## 2. Measure the right layer: ingestion and indexing are two different axes

Use a simple diagram to name data stages:

```text
Application traffic
    ↓ instrumentation and trace context propagation
Generated spans
    ↓ ingestion controls, limits, and transport
Data ingested into Datadog
    ↓ retention filters and data-keeping mechanisms
Spans indexed for retention search
    ↓ queries, dashboards, opening traces, investigation
Evidence used by operators
```

Changing a retention filter affects post-ingestion retention/indexing. It does not itself reduce the data sent by the Agent and ingested by Datadog. Thus, if the goal is reducing ingested bytes, measure and change at the appropriate ingestion layer. [Datadog Trace Retention documentation](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

APM usage metrics to know include:

| Metric | Role in evaluation |
| --- | --- |
| `datadog.estimated_usage.apm.ingested_bytes` | Track ingested data volume in bytes |
| `datadog.estimated_usage.apm.ingested_spans` | Track ingested span volume |
| `datadog.estimated_usage.apm.ingested_traces` | Track ingested trace count within the scope recorded by the metric's mechanism |
| `datadog.estimated_usage.apm.indexed_spans` | Track indexed span volume within the usage metric's scope |

Datadog distinguishes ingestion by bytes from indexing by spans. The `ingested_traces` metric should not automatically be treated as a counter of all trace types under every sampling mechanism; current docs describe head-based sampling scope. Verify definitions and aggregations before using. [APM Usage Metrics documentation](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Do not switch units midstream: 1 trace is not equivalent to 1 span, and 1 span does not have a fixed byte size. A request generating more child spans or large attributes can increase ingestion volume even when request counts stay unchanged.

## 3. Lock down the measurement contract for each indicator

Each indicator should have a short description covering scope, unit, source, and denominator. Example:

```text
Indicator: ingested bytes per checkout request
Numerator: ingested bytes of the agreed checkout scope
Denominator: checkout request count from a traffic source independent of retained spans
Time range: same 1-hour window, same timezone
Grouping: env, normalized endpoint, application version when needed
Exclusions: synthetic and load tests if outside evaluation target
Limits: byte attribution scope must remain consistent across both periods
```

Numerator and denominator must refer to the same subject. If the numerator includes bytes for the entire downstream chain while the denominator is only incoming requests on one endpoint, explicitly label it full-chain bytes per incoming request rather than calling it the service's bytes generally.

When attributing by `sampling_service`, bytes are assigned to the service making the sampling decision; when by `service`, the perspective is the service emitting spans. The two groupings serve different questions. Do not sum reports across different dimensions and call the result new total traffic. [Explanation of the sampling_service dimension](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Before writing dashboard formulas, check whether a metric is a count, rate, or gauge, along with its rollup and time-aggregation behavior. Summing per-second points without accounting for time intervals can yield wrong totals. This lesson uses totals computed accurately over the same window rather than imposing one query syntax on all metrics.

## 4. Build a sufficiently representative baseline

A baseline is pre-change data with context, not just a single-point snapshot. Pick an observation period covering relevant fluctuations:

- Peak and off-peak hours.
- Weekdays and major batch runs.
- Popular endpoints and low-traffic flows.
- Error, slow, and retry scenarios the team routinely investigates.

If the system has a clear weekly cycle, comparing two adjacent hours may lack representativeness. If a change must roll out quickly, start with a short window while recording limits and scheduling confirmation over a longer cycle.

Record factors that can shift measurements even when sampling stays unchanged:

| Factor | Possible impact |
| --- | --- |
| Traffic drops | Absolute volume drops naturally |
| Endpoint mix changes | Spans/request and bytes/request shift |
| Release adds instrumentation | More spans or attributes on the same request |
| Service call architecture changes | Longer traces or more branches |
| Dependency incident | More retries, errors, and longer traces |
| Scaling instances up or down | Per-instance limits can alter aggregate behavior |
| New synthetic/load tests | Adds traffic differing from real users |

Mark deployments and configuration changes on the same timeline. If an application release occurs simultaneously with a sampling change, do not attribute the entire shift to sampling before isolating impacts.

## 5. Normalize volume by traffic

For a window with:

```text
R = request count from an appropriate traffic source
B = total ingested bytes
S = total ingested spans
I = total indexed spans within usage metric scope
```

You can compute:

```text
Ingested bytes/request    = B / R
Ingested spans/request    = S / R
Indexed spans/request     = I / R
Ingested bytes/span       = B / S
Indexed/ingested ratio    = I / S
```

Compute only when the denominator is valid and scopes are compatible. If there is no traffic or data has not arrived sufficiently, display "insufficient data" instead of 0% or 100% success. The ratio `I/S` is a descriptive ratio of two selected metrics, not automatically a trace retention probability or the fraction of all data remaining searchable.

Example of two windows with equivalent traffic mix:

| Indicator | Before | After |
| --- | --- | --- |
| Checkout requests | 1,000,000 | 800,000 |
| Ingested bytes | 120 GB | 60 GB |
| Ingested spans | 60,000,000 | 30,000,000 |
| Indexed spans | 6,000,000 | 2,400,000 |

Assuming decimal GB, normalized results are:

```text
Ingested bytes/request:
  Before: 120,000 bytes
  After:   75,000 bytes
  Drop:     37.5%

Ingested spans/request:
  Before: 60
  After:  37.5
  Drop:   37.5%

Indexed spans/request:
  Before: 6
  After:  3
  Drop:   50%
```

Absolute ingested volume dropped 50%, yet the per-request reduction was only 37.5% because traffic also fell 20%. Reporting only "reduced ingestion 50% thanks to configuration" conflates traffic effects into the conclusion.

## 6. Stratify to prevent overall averages from hiding issues

Service-wide normalization can still mislead if traffic mix shifts. For example, a catalog-read endpoint generates few spans, while checkout calls many dependencies. When catalog grows as a share of traffic, system-wide bytes/request can drop even though no endpoint group became cheaper.

Break down along dimensions that inform decisions:

| Analysis dimension | Question |
| --- | --- |
| Environment | Was production mistakenly reduced by a test policy? |
| Service or sampling service | Which service emits data, and which decides downstream volume? |
| Normalized endpoint | Which flow changed volume per request? |
| Final status | Do failed requests still have enough evidence? |
| Application version | Did a new release alter trace structure or attributes? |
| Ingestion mechanism | Did volume shift to errors, rules, or another mechanism? |

Not every usage metric carries every dimension. For unavailable dimensions, use appropriate supplementary sources and state limits explicitly, rather than adding a tag to a query and assuming the metric holds that data.

When needing a single comparable aggregate, you can fix weights by the baseline mix:

```text
Normalized volume = Σ (baseline request share of group
                       × volume/request of group in evaluation period)
```

This is a team-designed analytical normalization. It does not alter original data; keep both actual results and fixed-weight results to explain variances.

## 7. Measure quality with concrete investigation questions

APM data quality is not just span count. Use these dimensions to write test checks:

| Quality dimension | Practical check |
| --- | --- |
| Presence | Target requests or spans can be found |
| Completeness | Necessary services/spans exist to explain hypotheses |
| Linkage | Trace relationships and log/trace links work as designed |
| Attribute accuracy | `env`, `service`, `version`, endpoint, and business tags have accurate values |
| Searchability | Queries for target spans return results in the right data source |
| Timeliness | Data appears early enough for the required investigation cadence |
| Representativeness | Errors, slow cases, rare flows, and baseline samples are all present as targeted |

Define "completeness" by question. Investigating retries may require the first attempt, retry, and final outcome. For a validation error on the entry span, unrelated background activity is not strictly needed.

Do not use "average spans/trace dropped" as sole proof that traces are incomplete. Application structure or endpoint mix may have shifted. Compare expected call paths within the same request type.

## 8. Use a controlled test suite to check coverage

Create a list of known scenarios with timestamps and non-sensitive test identifiers. Example:

| Case | Known system outcome | Required APM evidence |
| --- | --- | --- |
| Normal success | Checkout completes | Entry span and primary dependencies at chosen coverage level |
| Final error | Payment fails, checkout errors | Final outcome and root-cause span |
| Recovered retry | First call errors, next succeeds | Distinguish dependency error from successful request |
| Slow due to dependency | Payment delayed under control | Dependency span and relevant wait time |
| Low-traffic flow | Reconciliation or authorized admin action | Identifying attributes and primary call path |
| Asynchronous | Task traverses queue per design | Link or trace context matching real architecture |

Calculate test coverage:

```text
Test coverage = cases where required evidence was found
                / cases generated and confirmed valid
```

The denominator must come from test run logs, load generators, or an independent confirmation source. If the denominator only counts traces found in Datadog, dropped cases vanish from the measurement and coverage can always look rosy.

This result proves coverage on the selected suite. It does not prove all of production has identical coverage. Combine controlled cases with live traffic observations and on-call feedback.

## 9. Evaluate span findability and trace context viewing separately

Someone may open a trace from the root span and see a dependency, while querying directly on an attribute present only on that dependency returns nothing in the selected indexed set. Therefore, each critical case should have two checks:

1. Find the span using the query an operator would use without knowing the trace ID.
2. Open the trace from results and confirm context suffices for investigation.

Do not use a pre-known deep link in place of step 1. In practice, responders usually know only service, time, endpoint, error code, or classification attributes, not the trace ID.

Verify the right search mode. Live Search on newly ingested data and searching indexed data can return different sets. Finding a case immediately upon generation does not prove it stays searchable in the historical window required by support processes. [Trace Explorer documentation](https://docs.datadoghq.com/tracing/trace_explorer/).

For log correlation, test both needed directions: trace to logs and logs to trace. Logs carrying a trace ID do not guarantee the corresponding trace was ingested and kept under current policy.

## 10. Separate investigation data from system health denominators

When retention prioritizes errors and slow cases, the indexed set is intentionally enriched with anomalies. Error rates computed directly on this set can rise after a change even while the true error rate stays flat.

For example, real traffic has 1,000 errors out of 100,000 requests. Keeping all errors and only 10% of successes in a simple model yields a kept set of about:

```text
Errors:            1,000
Successes:         9,900
Sample error rate: 1,000 / 10,900 ≈ 9.17%
True error rate:   1,000 / 100,000 = 1%
```

Do not report system degradation solely from this 9.17% figure. Verify which source supplies metrics for all-traffic health and which supplies spans for investigation.

Datadog distinguishes trace metrics from custom metrics generated from ingested spans. Custom metrics from spans depend on ingested data regardless of whether those spans are indexed by retention. If changing ingestion sampling, evaluate these metrics along with dependent dashboards and monitors. [Generate Custom Metrics from Spans and Traces documentation](https://docs.datadoghq.com/tracing/trace_pipeline/generate_metrics/).

For any trace metrics source, check how instrumentation/collectors generate stats in the architecture in use before treating it as an independent denominator. A counter drawn from retained spans themselves cannot prove retained spans lost no data.

## 11. Understand limits of small samples and rare events

A check missing a rare error can be an expected consequence of sampling rather than a broken filter. In an ideal model with `n` independent events each having keep probability `p`, the probability of keeping zero events is:

```text
P(keep zero events) = (1 - p)^n
```

For example, only 5 rare events, each independently kept with 10% probability:

```text
P(zero samples) = 0.9^5 ≈ 59.05%
```

Thus, seeing zero samples remains highly likely. If requirements demand always having evidence for this error group, a 10% baseline rate does not meet the requirement merely because total service volume is huge.

This formula does not apply mechanically to every Datadog mechanism. Spans in the same trace can share sampling decisions; rates can shift over time, mechanisms, or limits; datasets may already be prioritized by error and latency. Before extrapolating with weights, you must know the object's real selection probability and overlapping retention paths.

Without those conditions, reporting observed counts with explicit limits is far more trustworthy than an estimate that looks precise yet rests on probabilities nonexistent in the actual config.

## 12. Measure utilization effectiveness instead of hypothetical spend cuts

An effectiveness indicator suite can include:

| Indicator | Meaning | Limit |
| --- | --- | --- |
| Ingested bytes/request | Normalized usage at ingestion layer | Depends on mix and span size |
| Indexed spans/request | Normalized indexing usage | Not directly the count of useful traces |
| % of investigations with enough evidence | Capability to serve defined questions | Depends on representativeness of test suite |
| Time to first evidence | Effort to query and locate traces | Requires consistent process and experience level |
| % needing repro for extra data | Observation gaps during investigation | Can be influenced by incident type |
| Usage per service/flow | Spot unexpected volume spikes | Requires consistent attribution and denominators |

Do not call every indexed span a useful span. A useful span must help answer a concrete operational question, such as identifying which dependency retried or which version introduced an error.

`estimated_usage` metrics are suited for tracking trends and spotting spikes. When needing to verify actual cost, reconcile usage reports against applicable plan terms. Do not take percentage span reduction times the total bill, because bills can include allotments, commitments, other product dimensions, and specific pricing mechanics.

You can report: "Indexing usage per request dropped 50% within measured scope, mandatory test suite passed; billing impact to be reconciled at the usage cycle." This phrasing ties conclusions to actual evidence.

## 13. Design dashboards around decisions to be made

A change-evaluation dashboard should have four readable sections:

### Volume and traffic context

Display requests, ingested bytes, ingested spans, indexed spans, and per-request ratios. Add annotations for change times, deployments, and test windows. Allow filtering at minimum by environment and service.

### Breakdown of volume drivers

Show top volume-contributing services, ingestion mechanisms, and watched groups. View both span-emitting services and sampling-decision services when relevant to the question. Do not look only at org-wide totals.

### Quality and coverage

Show results of mandatory cases, counts of cases missing attributes, missing trace relationships, or unfindable in the indexed dataset. Separate "no error occurred" from "error occurred without evidence."

### Investigation effectiveness and actions

Show pass/fail status against criteria, tracking owners, and next review milestones. Link to saved investigation queries and change records in existing workflows.

An example set of evaluation criteria might be:

```text
Volume:
  ingested bytes/request drops at least 25% across equivalent endpoint groups
  no critical service rises unexpectedly without explanation

Quality:
  mandatory cases achieve full required evidence
  no loss of attributes serving primary investigation queries

Operations:
  no increase in uninvestigatable cases due to missing data
  owner assigned to confirm after a full traffic cycle
```

These are illustrative criteria. Teams must choose thresholds based on risk, budget, and their system's investigative needs.

## 14. Roll out changes in measurable steps

### Before the change

Record old config, hypothesis, target scope, baseline, and rollback criteria. List dashboards, monitors, and span-generated metrics that could be affected. Verify independent measurement data is available for post-change evaluation.

### During application

Prefer an explainable scope, such as one service or endpoint group. Avoid changing ingestion sampling, instrumentation, and all retention simultaneously if the goal is isolating each factor's impact.

Record when the configuration actually takes effect, not just when Save was clicked. With remote configuration or rolling deployments, instances may pick up changes at different times. Desired config and observed behavior must be reconciled.

### Immediately after change

Confirm new data still arrives, identifying tags are accurate, and no unintended drops appear. Ingestion Controls provides visibility into ingested volume and sampling/drop reasons; resource limits or rate limiters can make behavior diverge from nominal configured rates. [Ingestion Controls documentation](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/).

### After the observation window

Compare windows with complete data, exclude transition periods if needed, and document the exclusion method. Verify quality before declaring volume reduction a success. Continue observing through at least the key business cycles planned.

### When rollback is needed

Roll back or narrow scope if mandatory cases lose evidence, critical measurement dependencies break, or volume deviates unexpectedly without explanation. Rolling back config helps future new data; do not assume it recovers spans uningested or unkept during the prior period.

## 15. Example report with clear conclusions and limits

Suppose after changing checkout policy, having compared identical endpoint groups and equivalent windows, the team observes:

| Result | Observation |
| --- | --- |
| Ingested bytes/request | Down 37.5% |
| Indexed spans/request | Down 50% |
| Mandatory cases | 12/12 cases have sufficient evidence |
| Auxiliary cases | 18/20 cases have sufficient evidence |
| Two missing cases | Provider span lacked identifying attribute on retry branch |
| Time to find error traces | No significant increase in controlled drill |

The report should explain:

- Measurement scope is production checkout and selected endpoints, not the whole org.
- 12 mandatory cases passed, yet 2 auxiliary cases still have an instrumentation gap.
- Investigation time results come from a drill and need further confirmation during live operations.
- Usage dropped on normalized indicators; cost will be confirmed separately via usage reports.

A reasonable decision might be keeping the config in its current scope, fixing the retry-branch attribute, and re-testing before expanding. There is no need to declare the whole change a failure just because auxiliary cases remain unmet, yet also do not hide unmet cases inside an overall average.

## 16. Common mistakes when drawing conclusions

| Premature conclusion | What is missing |
| --- | --- |
| Volume dropped so sampling is effective | Traffic, endpoint mix, and quality not reconciled |
| Trace Explorer has fewer results so app has fewer errors | Indexed source changed its selection policy |
| Retention keeps 100% errors so every error has data | Errors must be ingested first, and filters still need precedence |
| Flame graph exists so every span in it is searchable | Directly test queries on target spans |
| Only edited retention so no need to check other dashboards | Queries relying on retained data can still change |
| Metrics generated from spans kept same definition so they are safe | Ingestion sampling can alter input span sets |
| One hour with no missing cases is enough | Rare flows and business cycles not yet observed |
| Indexed divided by ingested is trace keep probability | Units, scopes, and retention mechanics can differ |
| 40% fewer spans equals 40% lower bill | Billing dimensions and applicable terms not reconciled |
| Rollback recovers lost history | Rollback mainly affects new incoming data |

## 17. Lab exercise

Choose a test service with at least two endpoints having different trace structures. Design a small change to ingestion or retention, explicitly stating which layer you intend to affect.

Execute:

1. Write the hypothesis, volume criteria, and mandatory quality cases.
2. Pick a request source independent of retained spans as the denominator.
3. Collect baseline including volume, traffic mix, and controlled case evidence.
4. Record configuration and effective timestamp, then apply within the test scope.
5. Reproduce success, final error, retry, and slow cases.
6. Check both span-search queries and context when opening traces.
7. Compare absolute volume, volume/request, and individual endpoint groups.
8. Explain changes attributable to traffic, request mix, and data policy.
9. Check dependent dashboards/monitors and record limits of the results.
10. Decide to keep, tune, or roll back config, backed by evidence.

The output of the exercise is an evaluation sufficient for someone uninvolved in the change to understand: where data was reduced, what evidence remains kept, what remains unproven, and why the next operational decision makes sense.