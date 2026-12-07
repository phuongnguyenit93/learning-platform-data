# Accounting for Cloud Metric Latency in Queries and Monitors

A function may error at 10:00 while the platform metric only appears in Datadog several minutes later. If a monitor always evaluates data right up to the present moment, it can inspect a window with incomplete points, miscalculate rates, or trigger missing-data alerts. Reopening the chart later shows those past points backfilled so the line looks normal, making the earlier alert confusing.

This lesson belongs to the **Cloud and Serverless** chapter, guiding how to build Datadog queries and monitors that account for data arrival times. The focus is cloud metrics from integrations, paired with metrics from the Agent, applications, or serverless instrumentation when fast detection is required. Examples use AWS, though timeline construction and verification apply to other providers after confirming their collection mechanisms.

The goal is knowing **which time period** the monitor evaluates, **what data has arrived**, and whether that latency fits business response targets.

## 1. Distinguish Occurrence Time from Visibility Time

For any metric point, distinguish these milestones:

| Milestone | Meaning | Common Pitfall |
|---|---|---|
| Actual activity time | Request, error, or resource usage happens | May sit inside an aggregation interval |
| Metric point timestamp | Timestamp attached by the source | Can represent start or end of the interval |
| Source readable time | Cloud API/stream published the point | Datadog may not have ingested it yet |
| Datadog queryable time | Data passed through the collection pipeline | Usually not returned as a separate arrival-time field |
| Monitor evaluation time | Engine fetches data and compares threshold | Can intentionally shift the window backward |
| On-call notification time | Alert reaches the responder channel | Also depends on notification rules and delivery paths |

X-axis timestamps place points in the observed time interval, not a clock measuring when data reached Datadog. A point newly appearing ten minutes in the past is likely late-arriving data, not a rendering glitch.

For interval-based metrics, confirm which interval the timestamp represents before calculating “latency.” Subtracting the timestamp from current time only measures age of that timestamp, not necessarily full transport delay.

## 2. Resolution, Collection Cadence, and Availability Latency Are Three Different Quantities

**Source resolution** is the interval one value represents, such as one minute. **Collection cadence** is how often the collector polls APIs. **Availability latency** is how long data for that interval remains unqueryable where you need it.

A one-minute resolution metric is not guaranteed to arrive within one minute. It may wait for provider aggregation, crawler turns, then queues or API rate limits. Switching charts from lines to bars does not alter any of those steps.

Datadog documents that API-based cloud integrations use crawlers whose latency depends on the provider. Current docs cite a default AWS crawler interval of roughly 10 minutes, with service-specific exceptions; Metric Streams can reduce arrival time while still retaining some latency. Published figures are guidelines, not guarantees for every account and metric. [Datadog: Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/).

Document the collection mechanism per namespace. Metrics from streams, API polling, the Agent, and in-function libraries can share one dashboard while carrying very different timing traits.

## 3. Map the Data Path

```mermaid
flowchart LR
    A[Resource activity] --> B[Cloud aggregates metric]
    B --> C[API or stream becomes available]
    C --> D[Collector and delivery path]
    D --> E[Queryable in Datadog]
    E --> F[Monitor evaluates chosen window]
    F --> G[Notification]
```

When a chart is missing its trailing edge, hypothesize at the exact hop: source has not published, crawler has not run, API throttled, collector error, namespace excluded, or query filtering wrong tags. Increasing delay only helps data that arrives late; it will not fix missing read permissions or resources outside integration scope.

Maintain two independent views: **service health** and **pipeline health**. Missing fresh CPU points may reflect broken collection while the service runs normally. Old low CPU points do not prove the service is healthy right now either.

In reports, specify whether you mean “AWS API metric latency,” “metric stream latency,” or “notification latency.” Simply writing “Datadog is slow” obscures where to act.

## 4. Why Historical Charts Differ from Monitor Runtime

Suppose a point in the 10:00 bucket only becomes visible at 10:11. A monitor running at 10:06 with a five-minute window right up to now cannot use that point. By 10:20, looking back at 10:00–10:10 shows the backfilled data.

Separate two questions:

1. Given data arrived by now, what value does querying the historical period return?
2. During the 10:06 evaluation, which points did the engine see and what state did it record?

A historical query run now answers the first question. It does not automatically reconstruct the exact data state visible at 10:06. When investigating alerts, inspect monitor state/evaluation history and configured query rather than relying solely on a post-incident backfilled chart screenshot.

Never assume backfilled data automatically regenerates past alerts as expected. Verify active monitor behavior via actual evaluation history and monitor-type documentation rather than post-incident graph shapes.

## 5. Evaluation Window Defines How Much Time Is Aggregated

Let `W` be the evaluation window length. A monitor can take the average, maximum, or sum across the window before comparing to a threshold. Meaning depends on the aggregation:

- Ten-minute CPU average reflects sustained load, potentially smoothing out a brief spike.
- Ten-minute maximum preserves spikes, making it sensitive to single outliers.
- Ten-minute error sum totals errors in that period, requiring an appropriate metric type.

Increasing `W` captures more data and dampens short jitter. However, the trailing edge may still lack points from the source. A wide window can look “full enough” using older points while missing the most critical recent minutes.

Thus, choose `W` based on the business question and metric behavior. Never widen a window merely to suppress missing-data states without checking which timestamps the points represent.

## 6. Evaluation Delay Shifts the Evaluated Time Backward

Let `D` be evaluation delay and `T` be the monitor run timestamp. A simple timing model is:

```text
Evaluation window: from T - D - W to T - D
```

For example, at 10:30 with `W = 5 minutes` and `D = 15 minutes`, the monitor evaluates roughly 10:10–10:15. It does not aggregate 20 minutes of data, nor does it wait only once after monitor creation. Window length stays five minutes; every evaluation looks at an older slice of time.

Datadog recommends roughly a 15-minute delay for backfilled cloud metrics. This is a reference starting point; choose actual values based on your collection path and response target. [Datadog: Evaluation delay](https://docs.datadoghq.com/monitors/configuration/#evaluation-delay).

Boundaries in this example are a conceptual model; exact bucketing and edge points depend on the query engine. When verifying, inspect concrete timestamps and evaluation outcomes rather than reasoning purely from a `last_5m` label.

## 7. Understand the Detection Cost of Shifting Backward

Delay increases the chance data has arrived completely, while pushing the monitor's gaze further into the past. A brand-new incident may not yet sit inside the evaluated range. Actual detection time also depends on evaluation cadence, aggregation, breach duration, and notification routing.

For example, an error begins at 10:16. A monitor delayed by 15 minutes will not use 10:16 data during its 10:17 run. If the monitor averages a long window, the breach must also persist long enough to push the average over threshold. You cannot infer exact alert time purely as `W + D` for every condition.

Ask a concrete design question: if the service becomes unavailable right now, how soon must on-call know? If the answer is a few minutes while cloud metrics routinely arrive much later, add a faster signal rather than forcing the cloud monitor close to present.

Keep cloud metrics for confirming resource state and platform cross-checks; use more direct signals for fast response once their completeness and scope are verified.

## 8. Measure Availability Latency Through Repeated Observation

You do not need to guess a single delay across an entire cloud account. Pick representative metrics for the service, account, region, and collection method in use. For continuously reporting metrics, record snapshots of the exact same query at consecutive times.

| Hypothetical Source Bucket | First Seen During Observation | Age When Seen |
|---|---|---|
| 10:00 | 10:09 | 9 minutes |
| 10:01 | 10:13 | 12 minutes |
| 10:02 | 10:14 | 12 minutes |

The table is illustrative only. “First seen” is bounded by the spacing between checks, so measurement has quantization error. If the source revises values after initial appearance, also note when values stabilize under your chosen criteria.

Error metrics emitted only on failure are unsuitable as continuous freshness clocks. Seeing no new error points may be completely normal. Pick metrics with a continuous reporting contract or an explicitly designed test probe.

Measure during normal load, after deployments, and as account resource counts grow. Record latency distributions and tail delays; never rely on average alone to pick delay for a critical monitor.

## 9. Choose Delay and Margin with Rationale

A trial selection process:

1. Identify metric resolution, timestamp semantics, and collection path.
2. Observe availability timing under representative conditions.
3. Choose delay covering typical latency at your desired reliability level.
4. Add a justified safety margin, then recalculate detection-time impact.
5. Watch tail latency exceeding expectations as a collection issue to investigate.

No finite delay guarantees data arrives when the collection pipeline breaks. If tail latency spikes from API throttling, endlessly increasing delay slows alerts and hides the root cause.

For multi-metric formulas, stability depends on all required terms arriving, not just the fastest metric. Before sharing one delay, confirm numerator and denominator share the same period, resource group, and statistical meaning.

Document why `D` was chosen in config or runbooks so future maintainers know which latency it offsets. Re-verify when switching from polling to streaming or changing account scope.

## 10. Full Window Does Not Confirm All Data Is Complete

`require_full_window` controls whether the engine evaluates based on how buckets are populated. It has no way to prove the provider sent every observation. When the condition is not met, that evaluation may be skipped while keeping prior state. [Datadog: Metric monitor data window](https://docs.datadoghq.com/monitors/types/metric/#data-window).

This creates two traps. First, enabling full window on sparse metrics can cause the monitor to rarely evaluate. Second, a window with populated buckets can still contain partial counts or omit certain resource groups.

Choose full window based on metric contracts and alert intent. For a job running a few times an hour, requiring continuous bucket coverage rarely fits. For continuous metrics, verify full window alongside no-data behavior and delay.

Never treat full window as a “wait for cloud metrics” button. Delay shifts the evaluated period backward; full window decides whether a period meets evaluation criteria. The two options solve different problems.

## 11. Distinguish Options Often Used Interchangeably

| Option or Concept | Question It Solves | What to Avoid |
|---|---|---|
| Evaluation window | How long to aggregate for a value? | Using a huge window to mask unarrived data |
| Evaluation delay | How far back to look so data arrives? | Setting too large and slowing incident response |
| Require full window | Evaluate when buckets lack coverage? | Thinking it proves the source finished sending |
| New group delay | Wait on new groups before alerting? | Using it to offset recurring lag of existing groups |
| Missing data behavior | What state applies when query returns nothing? | Equating missing data with zero |
| Recovery/auto resolve | When does an alert state end? | Assuming resolved notification proves system recovery |

New group delay governs newly appearing groups in multi-alerts; it does not substitute for evaluation delay across ongoing evaluations of existing groups. Option names and support also vary by monitor type. [Datadog: New group delay](https://docs.datadoghq.com/monitors/configuration/#new-group-delay).

When inheriting an existing monitor, read its query and all timing/missing-data options before adjusting thresholds. A right threshold still misbehaves if the engine reads the wrong window or handles missing data improperly.

## 12. Missing Data Does Not Mean Zero

An empty query can stem from source non-emission, broken integration, tag changes, zero matching resources, or idle workloads. Zero is a measured value; it only applies when the metric contract explicitly defines it.

For example, “no error metric seen” can mean zero errors reported or a broken collection path. For queue backlog, missing points do not prove an empty queue. For CPU, holding a stale value tells nothing about current CPU.

Check the exact missing-data setting on the monitor. Configurations may allow showing NO DATA, keeping prior state, evaluating as zero, or resolving OK. Never assume green status always reflects a fresh measurement. [Datadog: Troubleshooting No Data](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/).

Test both groups that previously reported and groups that have never appeared. A tag-grouped monitor cannot know which resources ought to exist if they have never emitted a point. For mandatory resource monitoring, add inventory checks or an appropriate heartbeat signal.

## 13. Do Not Fill Gaps Just to Smooth Charts

Interpolation or carrying forward prior values can suit certain steady gauges, yet it invents no real measurements. Holding an old CPU number across a silent gap can mislead viewers into thinking status is current.

Zero-filling counts also requires understanding the source contract. For a metric allowed to omit zero-event intervals, filling zero can make sense when collection is healthy. Without a way to tell a quiet source from a dead collector, zero-filling masks outages.

Division formulas are sensitive to when two series arrive. Datadog notes sparse data and short windows can yield unexpected arithmetic results; a short delay can help align data availability in some scenarios. [Datadog: Monitor arithmetic and sparse metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/).

When using fill/default-zero functions, document where in the query they apply and how they alter semantics. Test missing numerator, missing denominator, and zero denominator cases. Never pick one fill function as a universal fix for all cloud metrics.

## 14. Be Careful with Rollups and Unclosed Buckets

Rollup aggregates data across time buckets. An open bucket may hold only partial data even though some points appeared. Picking an interval shorter than source resolution cannot create granularity the source never measured.

Datadog generally advises avoiding custom rollups in monitors due to window-alignment risks. If used, account for bucket alignment and delay at least equal to the rollup interval, then verify against source latency. [Datadog: Rollups in monitors](https://docs.datadoghq.com/dashboards/functions/rollup/#rollups-in-monitors).

Never invent a blanket formula claiming taking the maximum of source delay and interval is always safe. Real behavior depends on timestamps, unclosed trailing intervals, and publication times. Test evaluations near bucket boundaries.

When a dashboard and monitor disagree, compare exact timestamps, rollups, aggregations, interpolation, and filters. A one-day dashboard can auto-bucket differently from a five-minute monitor; identical metric names do not guarantee identical calculations.

## 15. Design Ratios Over Aligned Scopes

Suppose you need an error rate over a window. If errors arrive before totals, the ratio spikes falsely. If totals arrive before errors, the ratio dips falsely. Adding delay only helps if both sources eventually arrive completely and describe the exact same request set.

With two matching count metrics, distinguish total ratio from average of per-bucket ratios:

```text
Bucket 1: 1 error / 10 requests
Bucket 2: 9 errors / 990 requests

Window-wide ratio = (1 + 9) / (10 + 990) = 1%
Averaging the two bucket ratios gives a different result.
```

In Datadog metric monitors, `.as_count()` follows a dedicated evaluation path performing time aggregation before division when used properly; this option must match the metric type. [Datadog: as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Do not slap `.as_count()` onto every cloud gauge to “fix latency.” Check ingested metadata, units, and statistics. In ratios, both sides need matching filters and `group by`. Never divide sampled trace error counts by total platform requests and call it a complete rate.

If you want minimum traffic before evaluating a ratio, write an explicit condition and verify via supported monitor configuration. Never turn a zero denominator into a fake positive number just to force division to yield a value.

## 16. Configuration Example for Reading Mechanics Accurately

The example below shows a metric monitor on a **hypothetical custom count metric** `demo.cloud.errors`. It is not a mandatory AWS metric name or a drop-in configuration for every namespace.

```json
{
  "name": "Demo - errors in a delayed five-minute window",
  "type": "query alert",
  "query": "sum(last_5m):sum:demo.cloud.errors{env:staging}.as_count() > 5",
  "options": {
    "evaluation_delay": 900,
    "require_full_window": false,
    "thresholds": {
      "critical": 5
    }
  }
}
```

The condition reads as total errors exceeding five over a five-minute window shifted back 900 seconds. `require_full_window: false` allows evaluating even when the window does not satisfy full-window checks; it does not backfill missing data. The example leaves alert grouping, missing-data handling, and notification routing undefined, so complete those before operating.

Option names and applicability must be checked against the API for the exact monitor type used. Valid syntax does not prove the query hits the right metric, data arrives completely, or detection speed meets business targets. [Datadog: Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/).

Also inspect effective saved values, especially when monitors are managed via Terraform or tools with their own defaults. UI edits may be overwritten on the next config apply.

## 17. Combine Fast Signals with Cloud Metrics

| Need | Potentially Suitable Signal | What to Confirm |
|---|---|---|
| Users cannot reach endpoint | Synthetics or edge/client signals | Locations, endpoints, and check cadence |
| App request errors rising | App metrics or appropriate APM stats | Coverage, sampling, and error semantics |
| Function timeouts/runtime errors | Platform signals and enhanced metrics if available | Runtime, collection path, actual latency |
| Cloud resource overload | Cloud metrics and Agent data where fitting | Whether both sources measure the same resource |
| Collector/integration stopped collecting | Integration health signals and expected freshness | Which groups should report continuously |

This splits observation questions rather than requiring every source everywhere. A direct source can also lag, drop, or hit limits. Use it for fast alerting only after confirming its reporting contract and failure behavior.

If two monitors on two sources detect the same impact, coordinate notifications and runbooks so responders know they complement each other. Never sum metrics across two sources as independent request sets. Delayed cloud metrics can corroborate platform context after a fast alert rather than racing to be the first signal.

## 18. Do Not Mix “Current” Data of Different Ages

A dashboard showing near-real-time APM latency beside 10-minute-delayed cloud CPU can mislead viewers into false causality. Side-by-side peaks only make sense when timestamps, sources, and comparison windows are properly understood.

Label dashboards clearly with source, unit, aggregation, and expected delay. When investigating a 10:00 incident, select an absolute range spanning that period and wait for needed cloud data to arrive rather than looking only at `last_5m` per widget.

You can organize widgets into “fast response” and “platform confirmation” groups while explaining their data scopes. Trailing gaps should be recognized as unarrived data rather than drawn down to zero by default.

For summary reports or SLOs using cloud metrics, define a freeze/cutoff time and update rules for late arrivals. Closing a report too early risks an incomplete denominator. Never substitute current monitor state for complete figures across an entire reporting period.

## 19. Verify Monitors with Two Forms of Evidence

**Historical preview:** tests query, thresholds, aggregations, and simulated state transitions against existing data. This helps catch bad thresholds or wrong math.

**Real-time monitor observation:** during a controlled test window, log when the source emitted data, when Datadog showed it, and when the monitor recorded states. This tests late-arrival behavior that backfilled charts hide.

Datadog provides Source Data and Evaluated Data in previews to separate input series from alert evaluation results. Use them alongside monitor history when verifying configs. [Datadog: Preview graphs](https://docs.datadoghq.com/monitors/configuration/#preview-graphs).

Test cases should include: normal operation, sustained breach, brief spike, delayed arrival, stopped source, new group, zero-traffic workload, and one missing side of a ratio. Record expected state before testing so results are not rationalized after the fact.

## 20. Scenario: No-Data Alert While History Shows Full Points

A team gets NO DATA at 14:07 on a cloud metric. At 14:25 they reopen the chart and see complete 14:00–14:10 data. The monitor uses `last_5m`, zero evaluation delay, and API polling.

A sound investigation sequence:

1. Confirm exact monitor, group, account, region, query, and time zone.
2. Read the 14:07 state/evaluation rather than inferring from the chart opened at 14:25.
3. Inspect the collection source and observe when new points appear.
4. Rule out permission errors, tag edits, or excluded namespaces.
5. Test an appropriate delay in a test scope while holding the business threshold fixed.
6. Re-measure false no-data alerts and true breach detection time.

If delay eliminates false alerts yet detects real outages too slowly, keep the conclusion scoped: configuration addressed late data, yet this metric source does not meet response targets. Add a verified fast signal rather than cutting delay back down just to make responders see an earlier notification.

## 21. Hands-On Practice in a Test Environment

Prepare a test metric or resource with a clear reporting contract, a test monitor routed away from operational channels, and a timing log. This lesson does not require touching production clouds or disrupting live collection pipelines.

### Step 1: Profile the Source

Record metric, type, unit, statistic, API/stream/Agent source, resolution, tags, and timestamp semantics. Fix a repeatable query; never alter filters mid-measurement without recording it.

### Step 2: Observe the Trailing Edge

Re-read the same near-present window at a reasonable cadence. Note when a bucket first appears and when its value changes if applicable. Do not poll so aggressively you trigger rate limits yourself.

### Step 3: Compare Windows and Delays

Run test monitors with identical thresholds and queries but different timing views: one near present, one shifted back per your latency hypothesis. Do not conclude from historical previews alone; watch real evaluations over the test window.

### Step 4: Controlled Missing-Data Test

On a test source you control, induce an absence of data and watch missing-data behavior. Distinguish emitting no point from emitting a real zero point. If you cannot control the source, use sample data/pseudocode and note the limit rather than disabling live integrations.

### Step 5: Verify a Ratio Formula

Use two scoped test count metrics. Stagger arrival between numerator and denominator within permitted limits, checking results before/after delay and with zero denominators. Confirm whether the monitor computes ratio of sums or sum/average of ratios.

### Step 6: Close the Test

Document chosen delay, rationale, measured detection time, and missing-data behavior. Delete or mute test monitors per environment procedures, stop test generators, and keep proposed configs for review. Never declare a test successful just because notifications stopped firing.

## 22. Handoff Template for a Cloud-Metric Monitor

```text
Business objective:
  Condition to detect and acceptable response time:

Data scope:
  Provider / account / region / resource / grouping tags:
  Metric / type / unit / statistic / collection mechanism:
  Which interval the timestamp represents:

Timing design:
  Evaluation window W:
  Evaluation delay D and selection evidence:
  Rollup if any, alignment, and rationale:
  Effective evaluation cadence:

Incomplete data:
  Require full window:
  Missing data behavior:
  Behavior for new, never-reported, and stopped groups:

Verification:
  Preview results and real-time observations:
  True alerts / lag-induced alerts / detection time:
  Complementary fast signals and pipeline owner:

Operations:
  Runbook, recovery threshold, and delay review triggers:
```

A configuration explainable via this table is far easier to maintain than a monitor noted simply as “delay 900 because cloud is slow.” When sources, account counts, or cadences change, you have a clear basis for deciding what to re-measure.

## 23. Operational Pitfalls to Watch For

- **Equating resolution with freshness:** one-minute points can arrive many minutes later.
- **Widening windows instead of adding delay:** pulls in older points while the trailing edge stays incomplete.
- **Enabling full window and assuming data is complete:** bucket checks do not prove all source points arrived.
- **Zero-filling every gap:** can make a dead collector look like a healthy system.
- **Using new group delay to fix recurring lag:** existing groups face the exact same lag on later reads.
- **Comparing an earlier monitor evaluation to a backfilled chart:** two different observation moments saw different data.
- **Computing ratios across misaligned scopes:** delay cannot fix semantic mismatches or sampling differences.
- **Shifting too far back to eliminate every false alert:** trades away response-time targets.
- **Treating green OK as fresh-data proof:** status also depends on missing-data rules, held states, and skipped evaluations.
- **Keeping old delays after switching collection paths:** misses faster detection or overlooks new latency.

## 24. Design Completion Criteria

A latency-aware query and monitor must clearly state which interval is evaluated, expected data completeness, and behavior when that expectation fails. There must be evidence backing delay, window, aggregation, and missing-data choices, plus measured detection time for business-meaningful events.

When cloud metrics cannot meet required response speeds, add suitable direct sources while retaining cloud metrics to verify platform state. Review latency whenever integrations, streaming, account scopes, or resource groupings change, as that forms part of the monitor's operational contract.