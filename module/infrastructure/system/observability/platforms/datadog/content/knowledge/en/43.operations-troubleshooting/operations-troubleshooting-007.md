# Investigating discrepancies across dashboards, monitors, and SLOs

A dashboard shows 1% errors, a monitor is in ALERT, and an SLO reports an entirely different compliance level. These three results can stem from a misconfiguration, or all three can be accurate because they measure different questions. Adjusting thresholds simply to make colors match can mask a real incident or alter the meaning of an SLO.

This lesson is part of the **Operations and Troubleshooting** chapter and presents an evidence-based reconciliation sequence in Datadog: source, scope, time, math, missing-data policy, and state semantics. The focus is explaining results, fixing actual mistakes, and verifying usability after changes.

Metric names, tags, timestamps, and figures in this lesson are hypothetical learning models. Query examples are not guaranteed to exist in any live account. You do not need to create monitors, edit SLOs, or modify production dashboards to complete this lesson.

## 1. Distinguish displayed value, evaluation outcome, and target indicator

The three objects serve distinct purposes:

| Object | Typical question answered | Details to inspect |
|---|---|---|
| Dashboard widget | What does data look like in the selected scope? | Query, source, time picker, value-reduction method |
| Monitor | Did the alert condition hold during evaluation? | Query, evaluation window, threshold, grouping, state policy |
| SLO | What is the SLI attainment over the target period? | SLO type, good/bad or uptime definition, target window, target |

A dashboard can display the last point, average, or aggregated total. Datadog's Query Value widget lets you choose how points in the window reduce to a single number; a large number on screen is not automatically the instantaneous value. [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

A monitor is not simply a colored line on a chart. It carries evaluation timing, trigger conditions, recovery conditions, and missing-data rules.

An SLO is likewise not automatically the average of values plotted by a dashboard. Determine whether it measures event ratios or time ratios of good behavior.

An initial report should state:

> At observation time T, widget W displays value X with scope A; monitor M is in state Y for group G; SLO S shows SLI Z over period P.

This phrasing avoids assuming a bug prematurely while naming exact objects and scopes to audit. Saying "Datadog numbers disagree" does not tell anyone which three values need reconciling.

## 2. Establish one canonical baseline question

Before trying to make three numbers equal, agree on the question:

```text
Service:
Environment:
Request group or target:
Definition of failure or bad behavior:
Data source:
Absolute time window:
Result unit:
Intended calculation:
```

Hypothetical example:

> In checkout in prod, for defined payment requests, what percentage of requests failed between UTC timestamps A and B?

This question asks for a ratio of requests. It does not mean "how many minutes was the monitor alerting" or "peak per-minute error rate."

Map each expression to its denominator:

| Expression | Denominator |
|---|---|
| Failed request ratio | Total in-scope requests |
| Breaching interval ratio | Number of evaluated intervals or duration |
| Percentage of time monitor is not ALERT | Time per monitor-based SLO calculation |
| Remaining error budget | Allowed failure budget for the SLO target period |
| Number of groups in ALERT | Monitor's active groups at that instant |

These quantities relate to each other, yet they are not interchangeable. A small cohort with a high error rate can trigger a grouped monitor while the service-wide error ratio stays low.

Reconciliation has two valid outcomes:

1. Prove objects sharing the exact same definition produce consistent results.
2. Explain why objects with intentionally different definitions produce different results.

The second outcome is equally valid. Never rewrite a time-based SLO into a request-based one just to mirror a dashboard if operational goals still require time-based tracking.

## 3. Capture configuration and results at the same timestamp

A screenshot often omits settings hidden inside editors. Preserve enough configuration context to explain the numbers.

| Property | Dashboard | Monitor | SLO |
|---|---|---|---|
| Object ID | Widget and dashboard | Monitor ID or name | SLO ID or name |
| Source | Metrics, logs, indexed spans, or other | Monitor type and query | Metric-based, monitor-based, or Time Slice |
| Full query | Including formulas/functions | Including math and modifiers | Queries or source monitors |
| Filters and groups | Including template variables | Evaluated group | Scope and selected groups |
| Timing | Dashboard/widget window | Evaluation window and delay | SLO period or viewing window |
| Value | Raw value and unit | Evaluated value and state | SLI, target, or budget |
| Missing-data policy | Fill and reduction | No-data, full-window, and options | Behavior per SLO type |
| Recent edits | Query revisions | Threshold or query edits | Definition edits or corrections |

You do not need to export the entire organization's configuration. Pick the three disputed objects and one narrow group or scope.

Recording observation time in UTC prevents one person from reading "now" after late data arrived while another inspects an earlier evaluation snapshot.

If configurations were edited recently, separate:

- How the current configuration will evaluate going forward.
- How the monitor actually evaluated at incident time.
- Under which definition and corrections the SLO displays history.

Never use a freshly edited query to explain an older alert without checking the edit timeline.

## 4. Verify the data source and event definition

Sharing the label "error rate" does not prove two queries share a data source.

| Hypothetical source | Scope to confirm |
|---|---|
| Application-emitted metric | What does one point or count represent? |
| Built-in APM metric | Service/operation/resource level and measurement semantics |
| Log-generated metric | Filter at metric-generation path and dimensions |
| Indexed logs query | Subset of records retained and queryable |
| Indexed spans query | Subset of spans retained and query criteria |
| Synthetic or service check | Probe checks, not all end-user traffic |

For example, a dashboard counts error logs while a monitor uses failed request counts. One request can emit multiple error logs, or some failures might not emit that log category. Their numbers have no reason to match.

Align on exact definitions:

```text
What qualifies as an eligible request?
Where is failure determined?
Are retries counted per attempt or per business transaction?
Do client errors count as bad?
Under what conditions are requests excluded from scope?
Is sampling or selective retention active at the source?
```

Do not infer business rules from metric names alone. The SLI and instrumentation owners must confirm them.

When two sources cannot be made equivalent, document the boundary. Logs can investigate failure examples while metrics calculate rates, without expecting log sample counts to match metric totals line for line.

Lowering log indexing changes searchable log sets without affecting an independent metric stream in the same way. Trace each object back to its true underlying source before editing formulas.

## 5. Reconcile filters, template variables, and grouping

After source, verify which entities are included.

Example table:

| Attribute | Hypothetical Dashboard | Hypothetical Monitor | Hypothetical SLO |
|---|---|---|---|
| Service | checkout | checkout | checkout |
| Env | All | prod | prod |
| Region | All | Per region | Two selected regions |
| Endpoint | All | payment | payment |
| Version | New version only | All versions | All versions |
| Excluded groups | Excludes test cohort | None | None |

A single differing row can explain large discrepancies.

In particular, tags attached to describe a monitor or SLO asset do not mean its underlying query filters by those tags. Read the data query filters and group selection, not asset metadata labels.

Short workflow:

1. Pick one specific service, env, and group.
2. Expand dashboard query with template variables substituted by live values.
3. Compare include and exclude conditions.
4. Check for missing tags or renamed tag values.
5. Only scale back up to service totals once small groups are explained.

If a monitor groups by region while a dashboard plots the service total, one failing region can be diluted inside the global total. That can be intentional design: the dashboard tracks global scale while the monitor protects each region.

Never flatten monitor grouping to global average just to clear alerts. First confirm operational requirements permit good regions to mask a failing region.

## 6. Align data windows to evaluation timing

"Last 5 minutes" on two screens rarely covers the exact same five minutes if inspected or evaluated at different times.

Monitors can configure an evaluation delay, shifting the window backward to wait for incoming data. When reconciling monitor history and evaluation graphs, Datadog instructs factoring in this delay to inspect the exact evaluated interval. [Monitor History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/).

Hypothetical example:

```text
Evaluation timestamp T:    10:10 UTC
Monitor window:            5 minutes
Evaluation delay:          2 minutes

Interval to compare:       ~10:03–10:08 UTC
Dashboard view:            10:05–10:10 UTC
```

This illustrates window alignment; real verification must match exact bucket alignment and timestamps of active configuration.

Also record:

- Rolling vs. cumulative window.
- Start timestamp of any cumulative window.
- Display timezone.
- Source delivery latency.
- Timestamp when snapshot was taken.
- Group and state-transition timestamps.

A monitor evaluating before late data arrives can differ from a historical query run afterward. Distinguish "result from data available at T" from "result re-queried for interval T later."

Do not invent arbitrary evaluation delays just to force numbers to match. Any delay change must balance source latency against detection speed requirements. Waiting longer yields fuller data but delays alerts.

## 7. Separate space aggregation and time aggregation

A query can apply several aggregation stages:

```text
Data per source
  -> aggregate across tags or sources (space)
  -> form time buckets (time rollup)
  -> evaluate formula
  -> reduce entire window to single scalar
  -> apply threshold or SLI definition
```

Verify exact stage ordering for your query type. This outline marks checkpoints to verify, not a claim that all products evaluate identically.

For metric queries, `rollup` governs time bucketing; Datadog also applies automatic rollup matching display resolution. Thus, wide windows can bucket at different granularity than short windows. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

Hypothetical spike example:

| Point in time group | Value |
|---|---:|
| 1 | 0 |
| 2 | 0 |
| 3 | 100 |
| 4 | 0 |

Average is 25, max is 100, and last is 0. All three values compute from the exact same points yet describe completely different behaviors.

A dashboard using `last` can show 0 once the spike passes. A monitor evaluating `max` over the window may still see 100. Inspect query settings instead of comparing status colors.

Separate two questions:

- Is there sufficient evidence that the spike occurred?
- Does the chosen aggregator match the alerting intent?

Never pick a new rollup just to smooth away a spike. For reconciliation, match scopes and aggregators in a diagnostic view; for editing operational assets, follow what needs protection.

## 8. Compute ratios from numerators and denominators first

For event counts, the ratio across total requests usually differs from the average of per-bucket ratios.

Purely hypothetical dataset spanning two 5-minute intervals:

| Interval | Total requests | Failed requests | Error rate |
|---|---:|---:|---:|
| A | 100 | 10 | 10% |
| B | 900 | 0 | 0% |
| Total | 1,000 | 10 | 1% across all requests |

Two calculations:

```text
Error rate across all requests:
  (10 + 0) / (100 + 900) = 1%

Time-weighted average of the two interval rates:
  (10% + 0%) / 2 = 5%
```

Max bucket rate is 10%; last bucket rate is 0%. Four values—1%, 5%, 10%, and 0%—all follow valid math. Only the agreed question selects the right one.

If the goal is "share of requests that failed over the window," ratio of sums directly answers it. If the goal is "average per-interval health," that is a distinct indicator and must be named accordingly.

In Datadog monitors, arithmetic queries using `.as_count()` follow an evaluation path changing time-aggregation order compared to default paths. For error rates, inspect modifiers and evaluation order rather than trusting metric names and a `/` symbol. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Illustrative query structure for hypothetical metrics, for semantic reading only:

```text
sum(last_10m):
  sum:checkout.requests.failed{env:prod}.as_count()
  /
  sum:checkout.requests.total{env:prod}.as_count()
```

Adjust structure to actual metric types and sources before use. This lesson does not require saving or running queries.

During investigation, plot numerator and denominator separately first. An empty or anomalous formula result often stems from one branch lacking data, mismatched filters, or an invalid denominator.

## 9. Check units, percentages, and metric type semantics

A value of `0.01` can represent 1%. A value of `1` can represent 1%, one request, or one request per second depending on definition. Display labels do not alter underlying math.

Checklist:

| Component | Example pitfall |
|---|---|
| Percentage scaling | One asset multiplies by 100 while another leaves as fraction |
| Time units | Nanoseconds, milliseconds, and seconds mixed |
| Count vs. rate | Interval event counts compared with per-second rates |
| Gauge | State values summed like event counts |
| Histogram/distribution | Non-equivalent aggregations across sources |
| Percentile | Averaging group p95s treated as global p95 |

Hypothetical example: a widget displays `250 ms`, while a monitor compares against threshold `0.2`, leaving unclear whether the underlying query carries seconds or milliseconds. Never evaluate thresholds before confirming raw units and formatting rules.

Query Value widgets support custom units and conditional formatting; color rules evaluate against raw values rather than auto-formatted display units. [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

For percentiles, track the exact observation set each percentile summarizes. Two regional p95s cannot reconstruct the true combined p95 across all requests via simple averaging.

If an SLO tracks "share of requests under latency threshold," the denominator is requests. If a dashboard plots p95, it tracks a distribution quantile. The two relate but are not identical metrics.

A sharp conclusion states "widget missing 100x percent factor" or "different percentile semantics," never "dashboard math is wrong" without arithmetic proof.

## 10. Confirm the exact SLO type

Datadog offers SLO types with distinct semantics. Check the active type before comparing numbers:

| Type | Primary basis | Reconciliation question |
|---|---|---|
| Metric-based | In-scope good and bad event counts | Are the exact same event sets counted? |
| Monitor-based | State history of source monitors | Are the same monitors, groups, and states checked? |
| Time Slice | Good condition per equal time interval | Are slice length and condition aligned? |

Metric-based SLOs compute SLI as good events over total eligible events. Current UI setups use `good` and `bad` queries; legacy `total` definitions follow compatibility handling. Read actual config rather than assuming legacy patterns. [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

In this lesson's good/bad model:

```text
SLI = good / (good + bad)
```

Conditions to check:

- `good` and `bad` share the same service, env, and time range.
- The two sets do not overlap unintentionally.
- No eligible events fall outside both `good` and `bad`.
- Retries and client errors follow agreed policy.
- Parent totals and subgroups share the same scope.

If the denominator is 0 or one branch has no data, do not automatically declare 100% SLI. Check how the SLO type and underlying data behave, plus business requirements during zero-traffic periods.

An SLO name or `availability` tag does not reveal its definition. Queries and settings are the evidence.

## 11. Distinguish request-based reliability from time-based reliability

Return to intervals A and B:

```text
A: 100 requests, 10 failed
B: 900 requests, 0 failed
```

Request-based SLI in this hypothetical dataset:

```text
Good = 990
Bad = 10
SLI = 990 / 1,000 = 99%
```

Suppose a time-based definition marks each 5-minute interval as good when its error rate does not exceed 2%. A is bad; B is good. One of two intervals is good, so the model's time-based SLI is 50%.

Datadog Time Slice SLOs evaluate uptime over equal slices using a metric condition; slice durations can be chosen from supported intervals. When importing a monitor definition, do not assume the monitor's rolling window carries over unchanged. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/).

The gap between 99% and 50% does not prove a calculation bug. One weights by request count, the other by interval duration in the example.

For Monitor-based SLOs, SLI derives from monitor state history rather than direct request ratios. With multiple monitors or groups, verify overall status rollup rules; never simply average row uptimes. `WARN` is also not treated the same as `ALERT` in these calculations. [Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

A monitor currently `OK` after interval B can coexist with a breaching SLO because the SLO still includes historical interval A. Compare matching periods before calling it a contradiction.

Never edit an SLO just to make percentages match without agreeing on a change to the reliability objective.

## 12. Missing data, fill modifiers, and non-equivalent states

A connected line on a graph does not prove real samples existed at every timestamp. Interpolation aligns series for arithmetic; `fill` choices govern how sparse series are handled. Check types, modifiers, and query configuration. [Interpolation and the Fill Modifier](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/).

Separate four states:

| State | Meaning to verify |
|---|---|
| Actual zero | Source or calculation genuinely yielded 0 per known semantics |
| No data points | No data returned in scope |
| NaN or uncomputable | Formula missing a branch or undefined operation |
| Carry-forward value/state | A rule holds prior history instead of new observations |

Monitors offer distinct missing-data behaviors, impacting Monitor-based SLOs differently. For instance, `Show NO DATA` versus `Show NO DATA and notify` can affect uptime/downtime accounting per current docs. Never treat all no-data options as identical. [On Missing Data Configuration](https://docs.datadoghq.com/monitors/guide/on_missing_data/).

Test cases should cover:

```text
Traffic present, zero errors
Traffic present, errors present
Valid zero-traffic period
Telemetry source stopped sending
Only numerator or denominator missing
A new group appears or stops reporting
```

Never add `default_zero()` just to keep graphs and monitors green. First confirm whether 0 accurately reflects the underlying quantity.

With multi-branch formulas, inspect each sub-query separately to isolate missing branches. Datadog also documents isolating arithmetic terms when debugging no-data. [Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/).

Keep "unknown due to missing telemetry" distinct from "service had zero errors."

## 13. Read evaluated monitor values and state timelines

Once the query is understood, examine how the monitor turns values into states.

Datadog separates Source Data from Evaluated Data in previews. One shows underlying series/query output, while the other shows what the monitor evaluates against current query and thresholds. Never infer full alerting behavior from raw source lines alone. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

Checklist table:

| Component | Question |
|---|---|
| Aggregator | Average, max, min, or sum over the window? |
| Comparator | Strictly greater (`>`) or greater/equal (`>=`)? |
| Alert threshold | Matching units? |
| Recovery threshold | Different from trigger threshold (hysteresis)? |
| Full window | Must the full window contain data to evaluate? |
| Evaluation delay | How far back is data delayed? |
| New group | Has the group passed its startup evaluation delay? |
| Missing data | How are gaps and states interpreted? |

Hypothetical logic example: alert above 5, recover below 3. After hitting 6 and dropping to 4, state may remain unrecovered per hysteresis policy. A widget turning green below 5 is not equivalent.

Monitor state and notifications are also two layers. Muting or scheduling downtime on a monitor does not set underlying metrics to 0 or automatically exclude that interval from an SLO.

For Monitor-based SLOs, Datadog explicitly notes muting a monitor does not alter SLO calculation. Thus, if a team expects "silenced notifications mean no downtime," correct that assumption and verify appropriate SLO rules. [Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

When investigating a historical alert, retrieve transition timestamps, evaluated values, and active config at that time. A monitor whose query was edited afterward cannot faithfully reproduce pre-edit evaluations.

## 14. Read SLI, error budget, and status corrections accurately

A percentage on an SLO page may be the SLI or the remaining error budget. They use different denominators.

Hypothetical math example:

```text
Target:              99.9%
Observed SLI:        99.95%
Failure portion:     0.05%
Allowed budget:      0.1%

Budget consumed in model: 0.05 / 0.1 = 50%
Budget remaining:         50%
```

There is no contradiction between a 99.95% SLI and 50% remaining budget. One percentage measures attainment; the other measures remaining failure margin against the target.

Datadog calculates error budgets from target and SLI; record exact field names and target periods when reconciling. SLO status corrections can also shift calculations away from raw telemetry during adjusted windows, with behavior specific to each SLO type. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

Verify:

- Are you comparing SLI against error budget?
- Which target is selected?
- Which SLO period is displayed?
- Is a one-off or recurring correction active?
- Does the correction belong to this SLO directly or match via tags?
- Is the detailed view toggling corrections on/off?

Never apply a status correction just to force numbers to align with a dashboard. Corrections must reflect authorized policy and documented evidence for adjusted intervals or conditions.

If valid corrections explain the difference, report the divergence and show equivalent unadjusted readings. If a correction was mis-scoped, treat it as an impactful policy edit rather than a formatting tweak.

An SLO still meeting its long-window target does not invalidate a monitor firing on a current outage. Earlier healthy history keeps the rolling SLI high.

## 15. Runbook for reconciling over a fixed window

Follow this sequence for a focused reconciliation.

### Step 1: pick two concrete results to compare first

Do not compare every widget with every monitor at once. Pick one widget and one evaluation, or one SLO and one matching metric. Record IDs, group, and timestamp.

### Step 2: define the canonical question

State whether you are measuring requests, time, quantiles, counts, or budget. If the two assets intentionally answer different questions, explain the distinction instead of forcing parity.

### Step 3: inspect sources and scope

Compare underlying metrics or event sets, filters, env, service, endpoints, groups, and template variables. Inspect numerator and denominator separately in formulas.

### Step 4: lock the time window

Use absolute timestamps and record evaluation delay, cadence, and SLO period. Avoid chasing a sliding "now" window while investigating.

### Step 5: calculate a small subset by hand

Take one group and a few buckets to separate ratio-of-sums vs. average-of-ratios, max vs. avg, and event-based vs. time-based math. You do not need full history to spot a formula difference.

### Step 6: inspect missing data and state rules

Inspect fill, missing-data settings, full-window options, alert/recovery thresholds, and transition history. If one query branch lacks data, note it explicitly rather than replacing all branches with zero.

### Step 7: check SLO-specific rules

Identify SLO type, target, period, groups, and corrections. Keep SLI, budget, and alert state distinct.

### Step 8: classify the conclusion

| Conclusion category | Example phrasing |
|---|---|
| Valid difference | Dashboard measures requests; SLO measures time slices |
| Misconfiguration | Dashboard includes staging while goal is prod only |
| Incomplete data at evaluation time | Late metrics caused live evaluation to differ from backfill query |
| Definition changed | Monitor query edited after the alert fired |
| Insufficient evidence | Historical config or point-in-time data unavailable |

Change configs only after root cause and intent are clear. When editing, record before/after definitions and verification steps so others can audit impact.

## 16. Practice scenarios for distinguishing causes

### Scenario A: service total looks fine while one region fails

Hypothetical numbers:

| Region | Requests | Failed | Error rate |
|---|---:|---:|---:|
| region-a | 100 | 20 | 20% |
| region-b | 9,900 | 0 | 0% |
| Service total | 10,000 | 20 | 0.2% |

The global dashboard displays 0.2%. A per-region monitor can alert on `region-a` against a configured threshold. Neither result contradicts the other.

The distinguishing test filters the dashboard to `region-a` or recomputes totals over identical scope. Never remove grouping just to make global colors match regional alerts.

### Scenario B: `last` vs. `max` over the same window

A hypothetical metric takes values `1, 1, 9, 1` across a window. A widget using `last` displays `1`; a monitor using `max` evaluates `9`.

If the goal is catching any dangerous spike inside the window, `max` fits. If the goal requires sustained bad state, a different justified definition is needed. Differing numbers reflect different reducers, not necessarily a broken query.

### Scenario C: late-arriving data

At evaluation time, the denominator was incomplete. A few minutes later, late points arrived. A historical query run afterward differs from the monitor's recorded evaluation.

Verify actual timestamps and ingestion lag. If warranted, review evaluation delay or source delivery; never treat a later re-query as an exact replay of what the monitor saw live.

### Scenario D: SLO has remaining budget while monitor is ALERT

The SLO evaluates a long window; the monitor detects a fresh outage. A severe new incident can fire alerts long before exhausting the entire period's budget.

Verify by checking exact SLO period and budget alongside current monitor state. Immediate intervention may still be required even while the overall SLO remains compliant.

### Scenario E: dashboard bridges lines during telemetry outage

A continuous-looking chart line does not prove source continuity. Check actual raw points, fill rules, and pipeline health evidence. If a monitor reports no-data, explain it via missing-data policy rather than the visual continuity of interpolated lines.

Each scenario demands a conclusion naming the exact measured quantity. "Valid difference" applies only when supported by explicit math or configuration evidence.

## 17. Exercise: calculate and reconcile three meanings

This exercise works on paper without touching live accounts. Consider two disjoint 5-minute intervals:

| Interval | Total | Failed | Good |
|---|---:|---:|---:|
| A | 100 | 10 | 90 |
| B | 900 | 0 | 900 |

Assumptions:

- Request set is complete and identically scoped.
- Good and failed are disjoint and partition total.
- No missing data.
- No status corrections or config changes.
- Both intervals serve as two equal slices in the model.
- Good criterion per slice: error rate at or below 2%.

### Part 1: compute four possible dashboard values

```text
Ratio of sums:
  10 / 1,000 = 1%

Average of the two interval rates:
  (10% + 0%) / 2 = 5%

Maximum rate:
  10%

Last rate:
  0%
```

Label each value with its exact full name. Calling all four "error rate" reproduces the exact ambiguity this lesson addresses.

### Part 2: compute request-based SLI

```text
Good / (Good + Bad)
= (90 + 900) / (90 + 900 + 10 + 0)
= 990 / 1,000
= 99%
```

This is the request-level ratio for the sample set. It corresponds to the 1% error ratio of sums, not the 5% average of interval rates.

### Part 3: compute two-slice SLI

A has 10% errors so it fails; B has 0% errors so it passes. One of two slices is good:

```text
Model slice-based SLI = 1 / 2 = 50%
```

Do not claim either the 99% metric SLI or the 50% time-based SLI is wrong simply because they differ. State the denominator clearly.

### Part 4: introduce one scope change

Suppose a widget accidentally includes staging with 1,000 error-free requests across those two intervals. The new ratio of sums becomes:

```text
10 / (1,000 + 1,000) = 0.5%
```

If monitor and SLO remain prod-only, a filter discrepancy adds another divergence layer. Fix according to actual scope requirements, not whichever number looks nicer.

### Part 5: build the proof table

| Item | Deliverable |
|---|---|
| Canonical question | Request ratio vs. time ratio |
| Source | Sample set and assumptions |
| Scope | Service/env/group |
| Timing | Two absolute model intervals |
| Math | Numerator, denominator, aggregation order |
| SLO | Type and good definition |
| Conclusion | Which differences are valid, which require fixes |

If an authorized Datadog lab is available, compare a diagnostic view against equivalent data. Do not create real corrections or edit live thresholds just to match exercise numbers.

## 18. Verify post-fix and leave a reusable definition

A fix passes acceptance when it answers the agreed operational question, not simply when three UI colors align.

| Criterion | Evidence |
|---|---|
| Right source | Metric name or event definition has an owner |
| Right scope | Filters and groups reconciled |
| Right timing | Absolute windows and delays explained |
| Right math | Units, rollup, formula, and reductions justified |
| Missing data accurate | Edge cases tested and semantics explicit |
| State accurate | Trigger/recovery thresholds fit requirements |
| SLO accurate | Type, period, target, and corrections verified |
| History documented | Old data, old definitions, and new changes separated |

Short closing note:

```text
Observed discrepancy:
Target quantity to measure:
Verified root cause:
Config or definition changed:
Verification calculation:
Impact on alerts and SLOs:
Non-reproducible historical portion:
Owner and follow-up:
```

Embed semantic notes directly inside assets or team docs: what qualifies as an eligible request, what good/bad mean, units, period, and protected groups. When sources or tags change, editors need to know which downstream assets depend on them.

Never widen collection, indexing, or sampling merely to resolve an aggregation discrepancy. Conversely, when underlying source data is insufficient, tweaking formulas alone will not conjure missing evidence.

Reconciling dashboards, monitors, and SLOs succeeds when every figure traces cleanly back to its source, scope, time window, and calculation; intentional differences are explained, and actual defects are repaired and verified against operational requirements.