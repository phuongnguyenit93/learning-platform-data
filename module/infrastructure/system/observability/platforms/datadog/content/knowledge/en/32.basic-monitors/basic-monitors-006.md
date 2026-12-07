# Behavior When Data Is Missing, Zero, or Late

A Datadog monitor needs more than the right threshold. It also must interpret situations where telemetry stops, an interval has value 0, or data arrives after the evaluation time. Confusing these cases can make a monitor look healthy when the collection path is broken, or generate false alerts for a source that emits sparsely and arrives late.

This lesson belongs to the **Basic Monitors** chapter and guides how to define data semantics, select missing-data handling, and verify behavior over time. Content primarily uses metric monitors, while noting differences for log monitors where needed. Metrics, figures, and scenarios are constructed for the lab; this article does not stop the Agent, create monitors, alter configurations, or send real telemetry/notifications.

## 1. Zero, Missing, and Late Are Three Different Events

| Case | What is actually known | What cannot yet be inferred |
|---|---|---|
| Source emits a point with value 0 | Source reported a quantity of 0 per contract | All other components are healthy |
| Query has no matching points | No result in the scope and time under evaluation | The quantity equals 0 |
| Point with old timestamp arrives later | Data was collected or backfilled late | That point was available at earlier monitor evaluations |
| A previously seen group disappears | That group no longer returns matching data | Whether the resource was deleted or only collection broke |
| A series has never been seen | No evidence that series is present | That the monitor automatically knows it must exist to alert missing |

For example, a queue reporting `queue_depth = 0` means that at that measurement there were zero items under the source's counting rule. If the queue depth metric stops appearing, check telemetry producers, filters, and worker lifecycles; do not immediately fill 0 and treat the queue as empty.

For application errors, a count of 0 only has meaning within the counted dataset. Having zero matching error logs could mean no errors occurred, or that pipelines/log indexes/filters did not deliver data to the monitor.

Define the contract before choosing a policy: must the source emit regularly even when idle, or only when events happen? Without answering that, there is no basis to decide whether missing data means 0 or a problem.

## 2. Choose Behavior According to How the Source Reports Data

Illustrative lab data contract:

| Constructed source | Type/reporting pattern | Expectation when system is normal |
|---|---|---|
| `lab.worker.cpu_pct` | GAUGE, 0–100, regular emission | Measurements exist even when CPU is low |
| `lab.worker.queue_depth` | GAUGE, regular emission | Can report 0 when queue is empty |
| `lab.checkout.errors` | COUNT per emission interval | Meaning of zero-error intervals must be explicitly specified by source |
| `lab.batch.completed` | Event/metric per batch run | Long spans without runs can be normal |
| Metric from cloud crawler | Has its own polling/backfill schedule | Can appear late relative to timestamp |
| Selected error logs | Only logs matching query/index | Does not represent all requests without such a contract |

Do not assign one policy to everything simply because names contain `count` or `metric`. A daily batch job does not share the freshness expectations of a continuously running worker CPU metric.

A contract should record:

- Unit, type, and set of measured targets.
- Expected emission cadence, including idle periods.
- What time the timestamp represents and potential latency.
- Whether tag/group keys are stable or change with resource lifecycle.
- Where the list of targets expected to be present is maintained.
- Owner of the collection path and responder when data is lost.

Do not use a threshold monitor as the sole inventory of resources that must exist. A target that has never appeared needs its own expected inventory or presence-checking mechanism.

## 3. Separate the Steps Turning Data into Monitor State

```mermaid
flowchart TD
    A[Measurement source or event] --> B[Collection, transport, processing]
    B --> C[Data available at evaluation time]
    C --> D[Query: scope, group, and window]
    D --> E[Aggregation, interpolation, and applicable formula]
    E --> F{Is there a result to evaluate?}
    F -->|Yes| G[Compare warning, alert, and recovery]
    F -->|Missing| H[Missing-data behavior of monitor type/config]
    G --> I[State and notifications per config]
    H --> I
```

This diagram is a framework for asking questions, not a universal internal execution order for every monitor. A query function or policy can synthesize a numeric quantity from a sparse interval; you must know where that number came from.

When seeing 0, document which case it belongs to:

```text
0 genuinely emitted by source
0 created by transformation/fill in query
0 produced by missing-data policy evaluating empty result
0 produced by formula over selected data
```

These four zeros look alike yet carry different evidence. Only the first directly states the source reported 0 per its contract.

## 4. What Do the Missing-Data Options Mean?

In monitor types with corresponding options, Datadog describes the following behaviors at [Configure Monitors — No data](https://docs.datadoghq.com/monitors/configuration/#no-data):

| Choice | Meaning when applied |
|---|---|
| Evaluate as zero | Replaces empty result with 0 to compare against threshold |
| Show last known status | Preserves prior state of group/monitor |
| Show NO DATA | Sets state to NO DATA |
| Show NO DATA and notify | NO DATA with notifications as configured |
| Show OK | Resolves state to OK per policy |

Option availability and exact names must be checked for the specific monitor type and UI/API in use. Do not invent a field just because you saw it in another monitor type's template.

`Evaluate as zero` does not mean always OK. If the condition is `x > 10`, 0 does not cross it; if the condition is `x < 1`, 0 satisfies the condition. Comparisons still apply to the numeric value produced by the policy.

`Show last known status` preserves state; it does not assert a fresh measurement or fresh data. An OK monitor can continue showing OK under that policy while still needing a check on source freshness.

`Show OK` is a state decision when data is missing, not proof the application recovered. Choose it only when the team understands and accepts that meaning for the tracked question.

## 5. Metric Monitors and Log Monitors Must Be Reconciled Separately

API options are grouped by type at [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/). For metric monitors, related settings such as `notify_no_data`, `no_data_timeframe`, `evaluation_delay`, and `require_full_window` must be read alongside the query and active features.

For log monitors, documentation notes that `count` evaluates missing data as 0 by default; other aggregations like `average` keep last known status. To show NO DATA when no matching logs exist or an existing group stops reporting, select the corresponding missing-data behavior. See [Log Monitor — No data and below alerts](https://docs.datadoghq.com/monitors/types/log/#no-data-and-below-alerts).

That creates two different questions:

```text
Log count:
  How many matching logs appeared in the window?

Average of duration across logs:
  What is the duration of logs that have a matching measure?
```

Having no logs can yield a `count` to compare, but cannot automatically synthesize a valid `average duration` measurement. Keeping prior state in a measure case does not turn it into a fresh measurement.

Log monitors also evaluate only configured supported sources/indexes. A Log Explorer chart finding logs in another source does not prove the monitor had that same data at the time.

In a policy, record **monitor type**, **query type**, and **saved missing-data behavior** together. Writing only "notify no data after a few minutes" without these leaves recipients unable to verify it.

## 6. Sources That Never Reported and Disappeared Groups

Datadog notes a monitor must be able to evaluate data before alerting on missing data; a query for a service that has never reported does not automatically alert as if it lost connectivity. See the note at [Configure Monitors — No data](https://docs.datadoghq.com/monitors/configuration/#no-data).

Lab example with two workers expected to exist:

| Worker | Observed telemetry | Problem to solve |
|---|---|---|
| worker-a | Reported regularly, then stopped | Detect signal loss of a known group |
| worker-b | Never reported with expected tags | Check onboarding, expected inventory, and query scope |

If the query has never seen `worker-b`, having no missing-data alert is not enough to conclude `worker-b` is healthy. Reconcile against an expected source: deployment roster, inventory, or a presence-oriented heartbeat.

In containerized systems, group names can change when pods/instances are replaced. Losing an old group can be normal lifecycle end or abnormal depending on workload. Pick group keys matching the target you want to track, not just the finest available tag.

A group dropped from status after a period with no data also differs from recovering via measurement. When reviewing history, record groups no longer retained and known lifecycle causes; do not turn UI disappearance into proof the issue was resolved.

## 7. Interpolation Is an Alignment Assumption, Not a New Measurement

Emitters may not report at identical timestamps. Datadog uses interpolation to align series during aggregation; documentation explains purpose and behavior at [Interpolation and the Fill Modifier](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/).

`fill()` options include `linear`, `last`, `zero`, and `null`; `null` disables interpolation. See syntax and limits at [Interpolation](https://docs.datadoghq.com/dashboards/functions/interpolation/).

Lab query example to view a gauge without default interpolation:

```text
avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host}.fill(null)
```

This is a reference metric expression, not executed. Disabling interpolation makes gaps clearer yet also alters how sources combine. Choose per query intent and verify impact; do not assume disabling is always better for every metric.

Compare using a constructed hand calculation:

```text
Samples to consider: 90, missing, 90

Taking only the two present measurements:  average = 90
Assuming missing interval equals 0:        average = 60
Assuming missing interval stays at 90:     average = 90
```

This table illustrates how adding assumptions alters math, not all Datadog aggregation steps. A flat line at 90 can contain interpolated values; it does not prove source measurements existed at every interval on the time axis.

For CPU, filling 0 when collection stops can drag the average down and hide loss of visibility. For a business count source with a clear contract, interval alignment may differ. Justify via source semantics rather than picking fill just to make the graph look nicer.

## 8. `default_zero()` Must Be Used Deliberately

`default_zero()` handles sparse intervals with 0 or interpolation when enabled. Per documentation, it applies after time/space aggregation; GAUGE has default interpolation. COUNT/RATE queried with `as_count()`/`as_rate()` already use zero-alignment so adding this function does not change that alignment. See [Default zero](https://docs.datadoghq.com/dashboards/functions/interpolation/#default-zero).

Example expression for lab analysis:

```text
default_zero(avg:lab.worker.queue_depth{env:lab,service:checkout})
```

Before using it, ask: does the source report queue depth regularly, can missing genuinely be interpreted as an empty queue, and how is interpolation interacting? Do not add the function merely to stop the monitor from showing NO DATA.

Effects depend on the condition:

| Generated 0 quantity | Example condition | Consequence to understand |
|---|---|---|
| Error count | `x > 5` | Does not cross this mark |
| CPU idle | `x < 10` | Satisfies the alert condition instead |
| Queue depth | `x > 100` | Can make condition look lower |
| Capacity/denominator | Used in division | Can render formula meaningless or unevaluable |

In UIs offering missing-data choices, current config docs note `default_zero()` can lock behavior to evaluating as zero and make other choices unavailable. Check actual saved configuration after modifying the query; see [Configure Monitors — No data](https://docs.datadoghq.com/monitors/configuration/#no-data).

Separate test cases: one missing interval in an existing series, an entire empty window, a disappeared group, and a group never seen. Do not infer behavior for all cases just because a chart shows zero across one sparse segment.

Query functions are not themselves mechanisms to discover expected worker lists or prove the pipeline is alive. If choosing a fill method, document both the rationale and the scenarios that would mislead the team if the source stopped reporting.

## 9. Ratios and Missing Denominators Must Be Treated as a Separate Question

An error rate often uses `errors/requests`. Both sides can arrive asynchronously, both be missing, or only one side remain present.

| Observed numerator/denominator | What can be stated |
|---|---|
| `Errors = 0, requests > 0` in same set | Basis exists to compute 0 rate for that set |
| `Errors > 0, requests` absent | Insufficient valid data to interpret a rate |
| `Errors = 0, requests = 0` | No traffic in the set, unlike a set with steady successful requests |
| Neither has points | Inspect collection pipeline and missing-data policy |

Do not replace a missing denominator with 1 just so the chart displays a number without documenting the new meaning. Nor insert zero into the numerator and assume the ratio still represents the application fully.

In Datadog, monitors with `as_count()` use an evaluation path that changes the order of arithmetic and time aggregation. For ratios needing total errors divided by total requests in the window, match the intent and cross-reference [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Documentation for `default_zero()` advises against using it for error-rate monitors with `as_count()` queries. In that case, prioritize understanding the metric contract, alignment, denominator, and evaluation path before adding fill functions.

An appropriate evaluation delay can give both sides time to arrive, yet cannot fix a source that never emitted a matching denominator or used different filters. Both data and math must be verified.

## 10. Late Data: Distinguish Timestamp from Availability Time

Constructed example for a gauge point:

```text
10:00 — timestamp attached to the data point
10:02 — monitor runs an evaluation
10:04 — the 10:00 point becomes available on the query path
10:10 — operator opens history graph, sees the point at 10:00
```

A point appearing on the graph at 10:10 does not prove the monitor had it during the 10:02 evaluation. Backfill makes current historical views differ from the dataset available when the monitor decided earlier.

Datadog describes this in [Adjusting No Data alerts for metric Monitors](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/). Thus, when investigating an old NO DATA, you need both evaluation time and source latency, not just a screenshot opened later.

Do not assume backfilled points replay every historical notification as though they arrived on time. Check monitor type mechanics and real evaluation history if you need conclusions about a specific alert.

Latency can stem from scheduled polling, buffering, network transport, processing, or emitters reporting with old timestamps. Incorrect timestamps from misconfiguration/clock skew are a separate problem. Record evidence-backed timestamps at each stage to avoid lumping every gap into pure Datadog latency.

If you overwrite timestamps to "now" just to force points into the latest window, time semantics are altered. Fix the timestamp source or pick suitable window/delay rather than masking that root cause.

## 11. Evaluation Delay Shifts the Window into the Past

Evaluation delay gives late-arriving sources extra time before evaluation. It shifts the window without extending its length and without making data arrive faster. See [Configure Monitors — Evaluation delay](https://docs.datadoghq.com/monitors/configuration/#evaluation-delay).

Lab example:

```text
Evaluation time: 12:00
Evaluation window: 5 minutes
Evaluation delay: 180 seconds = 3 minutes

Intended considered range:
  11:52 → 11:57
```

Comparing three designs at 12:00:

| Window and delay | Illustrative time range | Primary difference |
|---|---|---|
| 5 minutes, no delay | 11:55–12:00 | Includes newest minutes that may still lack data |
| 5 minutes, 3-minute delay | 11:52–11:57 | Evaluates a shifted window, keeping 5-minute length |
| 10 minutes, no delay | 11:50–12:00 | Longer window, yet still includes near-present portion |

Exact boundaries and intervals must be read in query/evaluation; the table explains time relationships so learners do not confuse delay with window.

Delay is a trade-off: it reduces the risk of evaluating before data arrives, yet increases detection latency for new conditions. Choose based on source, measured latency, and response needs. The number 180 in the example is not a recommendation for every cloud source.

Cloud metrics via crawlers have collection characteristics differing from the Agent; refer to [Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/). Do not apply a single delay across everything just because a dashboard mixes multiple providers.

## 12. Require Full Window and New Group Delay Do Not Replace Evaluation Delay

Require full window controls the data condition for an evaluation to execute. With sparse/backfilled sources, requiring it can make the monitor skip or show missing data; Datadog advises considering not requiring a full window in such cases at [Adjusting No Data alerts](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/).

Not requiring a full window allows evaluating with currently available data per the corresponding mechanism; it does not guarantee data is complete. If only a subset of emitters are still reporting and the query returns a result, the number can differ from the full set the team intends to monitor.

New group delay gives a new group startup time before alerting starts per config. It does not shift every window of an existing group to wait for cloud backfill. Cross-reference [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/).

| What needs solving | Mechanism to understand first |
|---|---|
| Points with old timestamps arrive late | Evaluation delay and source cadence |
| Windows missing points cause skips | Require full window and data sufficiency rules |
| New groups have noise during startup | New group delay and group lifecycle |
| Source expected to report regularly stopped | Appropriate missing-data detection/notification |
| Batch naturally sparse per schedule | Schedule contract and completion/presence tracking |

Change one factor purposefully and record outcomes. Increasing every delay at once can reduce messages yet make it hard to tell which mechanism fixed the issue or slowed detection.

## 13. Separate Metric Config from Missing-Data Config of Supporting Types

The two fragments below belong to two different examples. They illustrate field meanings and have not been saved to a monitor or sent via API.

**Lab metric monitor example with a 5-minute window and a source assumed to arrive a few minutes late:**

```json
{
  "options": {
    "evaluation_delay": 180,
    "require_full_window": false,
    "notify_no_data": true,
    "no_data_timeframe": 10
  }
}
```

In this fragment, `evaluation_delay` is in seconds and `no_data_timeframe` is in minutes. Values are just lab choices needing verification with real query/type. It is not a complete create-monitor payload and does not promise notifications always arrive at an exact wall-clock mark from the last sample.

**Log monitor example of a type supporting `on_missing_data`:**

```json
{
  "options": {
    "on_missing_data": "show_and_notify_no_data"
  }
}
```

This field is described in API options docs for supported types, including Logs. Do not arbitrarily combine all fields from both fragments into one monitor. Cross-reference [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/) and actual active configs.

With missing-data dropdowns, select the right behavior and check saved results, especially after adding or removing `default_zero()`. Do not conclude from a JSON parser accepting a fragment that the server applies that field to your chosen monitor type.

A useful configuration record includes query, source, grouping, and data conditions. Saving only four option numbers without context will not suffice to explain NO DATA later.

## 14. Separate Activity Signals from Presence Signals When Needed

If a metric only reports when errors happen, spans with no points may be normal per contract. Yet that source alone struggles to distinguish "no errors" from "the error emitter stopped working."

In a lab design, two separate questions can be used:

```text
Business question:
  Does error count or error rate exceed actionable levels?

Presence question:
  Is the component expected to run still emitting fresh signals?
```

Presence signals can rely on existing sources, heartbeats, or suitably designed run-schedule metadata. Record which stage it proves: process alive, Agent sending, job finished, or real requests hitting the app. A heartbeat does not by itself prove checkout is serving users well.

For scheduled batches, tracking completion before deadline may be better than demanding data every few minutes. For always-on workers, losing steady measurements can matter more than an interval with no error events.

Pick stable scopes and expected lists. Do not emit request IDs or user IDs as groups to build a presence monitor; those groups do not represent the inventory of resources that must stay alive. Signal cadence must also suit the goal while balanced against collection cost and lifecycle.

This is a separation of design questions. This lesson does not add heartbeats, change instrumentation, or emit new metrics.

## 15. Keep a Timeline to Know What the Monitor Saw When Deciding

A timeline table prevents judging past events solely from a current graph. Lab example:

| Event | Data timestamp | Availability time | What to record |
|---|---|---|---|
| Normal CPU sample | 11:50 | 11:50:20 | Source emits regularly, assumed low latency |
| Delayed CPU sample | 11:55 | 11:59 | Point unavailable at earlier evaluation runs |
| Genuine zero sample | 12:00 | 12:00:20 | Is a real source point, distinct from empty result |
| Worker stops reporting | No new samples | None | Track elapsed time and missing-data policy |

For each lab monitor evaluation, record:

1. Wall-clock time of the evaluation.
2. Window and delay, establishing the considered timestamp range.
3. Actual points available then, including groups/tags.
4. Transformations like fill, default zero, or formulas.
5. Computed value or lack of result/skip.
6. Prior/post state and actual notifications if permitted to test.

If a point arrives at 11:59 with timestamp 11:55, an evaluation before 11:59 cannot depend on an unavailable point. Read this timeline before concluding a monitor ignored a point visible later on a graph.

Also record when metrics/filters changed. A new query not matching old series can look like a lost source even though producers still emit under previous tags. Comparing contract and config history distinguishes the two causes.

## 16. Workflow for Investigating Unexpected NO DATA or Zero

Start by pinning down the event: does the monitor show NO DATA, does the query return 0, did a group vanish, or did users simply not receive notifications? They follow different diagnostic paths.

| Check scope | Specific question |
|---|---|
| Source | Was the source expected to report now and what value did it send? |
| Scope | Do metric name, service/env/host, and tags still match? |
| Timestamp | What time do points carry; is there skew or backfill? |
| Collection path | Which collection/transport/processing stages show evidence of life? |
| Query | Did type, aggregation, modifiers, interpolation, or formula change? |
| Window | Which data is inspected after delay, and are there enough points? |
| Group | Was the group seen before, newly created, or at end of lifecycle? |
| Missing-data policy | Is it keeping state, synthesizing 0, showing NO DATA, or resolving per choice? |
| Notification | Did state change while routing/downtime changed delivery? |

Datadog provides [Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/) to cross-reference common configurations. Use evidence at the exact timestamp and scope rather than merely extending wait times for every monitor.

A solid order of operations when tasked with investigating is read first, form a hypothesis, and change one factor in the lab. For example, if the source keeps sending yet timestamps always arrive late, check delay; if tags changed, delay will not fix a mismatched filter.

Do not stop a production Agent to simulate missing data without a dedicated test scope. If you only need to learn interpretation, timelines and synthetic fixtures suffice to distinguish the core cases.

If you lack access to read required sources or configs, document the missing piece for the owner. Do not copy sensitive data into wide reports just to prove a query once had points; minimal technical metadata is usually better initial evidence.

## 17. Lab Practice with Explicit Data Cases

Design the lab on assigned resources; production data is not required. You can start with an expectation table before performing any Datadog actions.

**Case A — Genuine zero.** Lab source sends queue depth 0 per regular reporting contract. Record timestamp, source point, and monitor-evaluated value. Confirm you do not call this case NO DATA simply because the number is 0.

**Case B — One missing interval.** In a known series, omit one data interval in the permitted fixture. Compare results with existing interpolation, with interpolation disabled, and with a chosen fill method. Record which quantity is measured and which is inferred.

**Case C — Entire window empty.** No matching points in the evaluation span. Observe the policy of the actual monitor type without extrapolating from Case B. If using `default_zero()`, check both altered UI options and actual results.

**Case D — Late point.** Create a synthetic timeline with different timestamp and arrival time. Compute the window without delay and then with delay. If permitted to test on a lab source, record evaluations before and after the point arrives.

**Case E — Old group disappears.** Pick a group that previously had data and observe its lifecycle once it stops reporting. Record state, no-data behavior, and whether the group is retained/evicted per supported config; do not watch only overall status.

**Case F — Never-reported target.** Note a worker expected in the lab inventory that lacks telemetry. Check how missing onboarding is caught, avoiding claiming the monitor proved that worker healthy.

**Case G — Ratio with insufficient data.** Test `errors/requests` with both present, missing numerator only, missing denominator only, and both missing. Compute intended outcomes per goal, then reconcile against the actual query's evaluation path if deployed.

For every case, label **design only**, **configured**, **observed**, and **unverified**. A saved configuration does not automatically mean transition cases have run long enough.

Do not send test notifications to real people or channels outside your assigned scope. Routing/delivery verification can be logged as not performed if the lab permits only reading and design.

## 18. Misconceptions to Avoid

| Misconception | What to re-verify |
|---|---|
| No points means 0 | Did the source send 0, or did query/policy create 0? |
| `default_zero()` always keeps monitors OK | `below` thresholds can trigger on 0; ratios carry distinct semantics |
| Continuous graph line means continuous samples | How are interpolation and rollup acting? |
| Keeping last known status means data is fresh | What are the latest source point and collection path status? |
| Show OK proves the app recovered | Is that a measurement or a missing-data policy decision? |
| Opening a graph later and seeing a point means the monitor saw it | When was the point available relative to the evaluation? |
| Increasing window equals increasing evaluation delay | One extends the dataset; the other shifts the window |
| New group delay waits for backfill on all evaluations | Which problems are new groups vs. late-arriving data? |
| Not requiring full window means data is enough | It only permits evaluation per mechanics on available data |
| Never-seen group will alert missing automatically | Where is the expected inventory tracked? |
| A log count with zero errors proves zero app errors | Which source/index/log subset does the monitor see? |

These prompts guide learners in interpreting and designing monitors. They do not certify that formal Content QA was run or verify an organization's real configs.

## 19. Missing-Data Policy Handover Template

```text
Tracking purpose / owner:
Monitor type / query type:
Evaluated metric or source:
Type, unit, and idle-period contract:
Expected reporting cadence / observed latency:
List of targets/groups expected to be present:

Filter / group keys:
Evaluation window / aggregation:
Interpolation and query functions:
Formula / numerator / denominator if applicable:

Actual selected missing-data behavior:
No-data notification option and timeframe per supported type:
Evaluation delay (seconds):
Require full window and accepted data meaning:
New group delay / relevant group lifecycle:
Auto-resolve or other mechanisms needing separate interpretation:

Fixtures for genuine zero / missing interval / empty window / late arrival:
Disappeared group / never-reported cases:
Timestamp and arrival-time timeline:
Expected results / observed results:
Tested routing/delivery scope:
Unverified limitations:
Previous config and rationale for change:
```

A trustworthy monitor keeps clear what the source measured, what the query inferred, and what the policy chose without fresh evidence. Separate zeros, missing data, and late arrivals; align windows, delays, and behaviors with each source's contract. When timelines and actual outcomes are recorded together, operations teams can explain state and resolve lost visibility without letting zeros mask problems.
