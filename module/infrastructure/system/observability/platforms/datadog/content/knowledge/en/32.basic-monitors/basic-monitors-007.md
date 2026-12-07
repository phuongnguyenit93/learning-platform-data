# Evaluation Delay, New Group Delay, and Require Full Window

A monitor can use the right metric and threshold yet still produce puzzling behavior: cloud data just appeared on a chart whereas earlier the monitor reported missing data; starting containers always trigger alerts; or a metric emitted only on errors is rarely evaluated. These situations require checking how the monitor chooses evaluation timing and conditions.

Three common options are `evaluation_delay`, `new_group_delay`, and `require_full_window`. They answer three different questions:

| Option | Primary question | Typical purpose |
|---|---|---|
| Evaluation delay | At the current time, where in the past does the evaluated data range end? | Give late-arriving data extra time to appear |
| New group delay | Has a newly appeared group started being evaluated yet? | Give new targets time to start up |
| Require full window | Does the window have enough data per rules to be evaluated? | Limit evaluation when data coverage falls short |

This lesson focuses on reasoning through and testing these options in Datadog, particularly for metric monitors. Not every monitor type supports the same fields. All illustrative numbers, services, and metric names are hypothetical; check real data before selecting operational values.

## 1. Four Time Concepts to Keep Separate

Before configuring delays, distinguish:

1. **Data point timestamp:** the time the metric value represents.
2. **Data availability time:** when that point has reached Datadog and can be queried.
3. **Monitor evaluation time:** when the system executes an evaluation run.
4. **Evaluation window:** the timestamp range of data included in that run's calculation.

For example, a point has timestamp 11:58 yet does not become available until 12:01. When opening the chart at 12:05, you see the point at 11:58. That does not prove the monitor at 11:59 could already see that point.

This distinction is critical for backfilled data: sources send data late while keeping old timestamps. Assess data status at the time the monitor ran, rather than only looking at a historical chart filled in afterward.

Also distinguish **evaluation window** from **evaluation delay**. A 5-minute window means pulling a 5-minute data span; a 2-minute delay means shifting that span backward by 2 minutes. Widening the window and adding delay are not the same operation.

## 2. Evaluation Delay: Shifting the Data Window into the Past

`evaluation_delay` is the number of seconds to delay the evaluated window. Datadog's official example shows a `last_5m` window with a 300-second delay, evaluated at 07:00, using data from 06:50 to 06:55. [Evaluation delay in Monitor API](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

For a standard rolling window, use this formula to understand the time range:

```text
T = evaluation time
W = window length
D = evaluation delay

Window start = T - D - W
Window end   = T - D
```

The formula helps identify the range to reconcile. It does not dictate the exact schedule of each evaluation run, timestamp boundary inclusion rules, or every custom schedule type.

### 2.1. Example of a 5-minute window with a 2-minute delay

Suppose the monitor evaluates at 12:00, all times in the same timezone:

| Configuration | Considered timestamp range |
|---|---|
| 5-minute window, delay 0 | Approx. 11:55–12:00 |
| 5-minute window, 2-minute delay | Approx. 11:53–11:58 |
| 10-minute window, delay 0 | Approx. 11:50–12:00 |

Two rows sharing the same start time in other examples still do not make them equivalent. Adding delay excludes near-present data from this evaluation's window; lengthening the window still includes that near-present portion.

```text
Time:          11:53        11:55        11:58        12:00
2-min delay:  [=========================]             T
Delay 0:                    [========================]
```

The illustration depicts only sliding windows, not an actual screenshot from Datadog.

### 2.2. When delay solves the right problem

Suppose a metric from an external source typically becomes available 60–90 seconds late. Without delay, the tail of the window can miss points that have not arrived yet. A 120-second delay is a justified test value in this hypothetical scenario: the window ends 2 minutes before present so data has extra time to arrive.

Measure the latency of the exact source in use instead of guessing from a single observation. Latency varies by provider, integration method, metric type, API rate limits, or periods of high load.

Datadog notes that data fetched via cloud crawlers has latency and recommends considering both window and evaluation delay; documentation also describes CloudWatch Metric Streams as a different collection path from crawlers. Thus, do not apply one fixed delay across every source simply because they share the label cloud metrics. [Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/)

A decision record could look like:

```text
Source: metric fetched by crawler from provider in a test environment.
Window: 5 minutes.
Observation: points with timestamp t usually become available later than t.
Test delay: chosen after measuring multiple normal and peak-load windows.
Trade-off: evaluate older data to reduce missing-tail windows.
Must check: are short incidents still detected within required time?
```

### 2.3. Delay cannot fix a lost data source

Evaluation delay will not make an unsent metric appear. Nor will it fix wrong tags, wrong query scopes, broken collection pipelines, or permanently dropped data.

If a metric stops reporting for an hour because the collector crashed, pushing the window back by a few minutes only makes you look at stale data longer. Monitor collection health or design suitable missing-data handling instead of continually raising delay so the monitor stops reflecting the problem.

Likewise, if timestamps are wrong due to clock skew or wrong units, delay can make the symptom harder to spot. Inspect timestamps and the data path before adjusting evaluation timing.

### 2.4. Delay adds both detection and recovery latency

An incident that just started may not fall inside the shifted window yet. After the system recovers, that window can also keep containing data from when the error occurred. This is an intentional trade-off to accept.

Do not describe notification delay with a simple additive formula for every case. Beyond evaluation delay, there are window length, aggregator, data cadence, evaluation schedule, recovery conditions, and notification delivery paths.

For example, a `max` condition can react differently from `avg` on the same window. If most points stay normal, the average may not exceed the threshold even though the window already holds one very high point.

## 3. New Group Delay: Waiting for New Groups

`new_group_delay` is the number of seconds to skip evaluation for a new group. It helps with targets that need startup time; this option applies to multi alert. Under current configuration docs, the new-group mechanism considers groups not seen in the last 24 hours. [New group delay](https://docs.datadoghq.com/monitors/configuration/#new-group-delay)

Groups are identified by the monitor's grouping dimensions. Example:

```text
Query grouped by host:
  host:worker-a
  host:worker-b

Query grouped by service,region:
  service:checkout-worker,region:ap-southeast-1
```

The two grouping schemes recognize new targets differently. Adding a host to a service makes `host:worker-new` potentially new. Yet `service:checkout-worker,region:ap-southeast-1` likely already existed before that host appeared.

### 3.1. Worker startup example

Suppose an illustrative gauge metric is `learning.worker.busy_pct`, from 0 to 100, emitted per host. In the learning environment, new workers have roughly a one-minute startup phase with high busyness before settling to baseline.

```text
Goal: detect sustained high worker busyness in operations.
Group: host.
Test new group delay: 120 seconds.
Rationale: avoid evaluating the group during expected startup phase.
```

This is not a universal recommended threshold. Values must fit real startup behavior and incident detection needs. If failed startups are also incidents needing early detection, you need an appropriate signal for that scenario.

When the wait ends, the monitor still evaluates according to the query, window, and remaining conditions. `new_group_delay` does not erase anomalous points already inside the window. Thus, there is no guarantee that once the wait expires all startup effects have already left the calculation.

### 3.2. New group delay does not delay the entire monitor

If `worker-a` already exists and is failing, `worker-b` appearing must not be misunderstood as giving every group an extra 120-second wait. The option handles new groups; it does not pause the whole monitor whenever infrastructure changes.

Also do not equate "application restart" with "new group." If grouped by `host` and the hostname stays the same, an application restart can remain in the exact same previously seen group. Conversely, if grouped by `pod` with ever-changing names, each rollout can create many new groups.

Therefore, choose grouping dimensions before choosing wait times. If every request gets a new ID and is used as a group, delay is no longer solving a meaningful startup phase. That is a sign to revisit the grouping design.

### 3.3. Do not use wait times to ignore actionable startup failures

There are two distinct questions:

```text
A. Is a ready worker consuming excessive resources?
B. Does a worker never finish starting or never become ready?
```

New group delay can help cut noise for A, yet delaying A does not create visibility into B. A service may need readiness data, rollout status, or another check to observe startup failures.

Document the acceptance criteria explicitly: "how long is a new group waited for at most in this alert design?" and "which signal detects failure to start?". That way, noise reduction does not become an unowned blind spot.

## 4. Require Full Window: Eligibility Condition to Evaluate

`require_full_window` applies to metric monitors and governs whether a window deemed full is required before evaluation. Current API docs note the default is `false` and recommend not requiring a full window for sparse metrics to avoid skipping evaluations. [require_full_window option](https://docs.datadoghq.com/monitors/guide/monitor_api_options/#metric-alert-options)

Distinguish clearly:

- **Eligible for evaluation:** does the data satisfy the window requirement?
- **Threshold violation:** does the calculation on the data meet the alert condition?

Full window belongs to the first question. It does not turn `avg` into `min`, does not count consecutive failures, and does not guarantee the data reflects the right business intent.

### 4.1. When full window is not required

The monitor can evaluate on data that does not span the entire window, provided other necessary conditions are met. Metric monitor docs state this mode can evaluate even with just a single point in the window. [Metric Monitor Data Window](https://docs.datadoghq.com/monitors/types/metric/#data-window)

This helps when a metric is naturally sparse, such as an emitter that outputs points only when events happen. However, having few points can make results sensitive to a single observation. Verify metric semantics and aggregation rather than assuming evaluability implies stable results.

Simplified example: after query processing only one valid point with value 95 remains in the window. An average over a one-point set equals 95. Not requiring a full window permits evaluating that value; it does not mean 95 was observed in every minute of the window.

Moreover, `false` does not synthesize 0 points for missing parts. Interpolation, fill, count/rate conversion, and missing-data handling are separate decisions of the query or monitor. Treating silent intervals as 0 requires a data basis and corresponding configuration.

### 4.2. The full window rule does not mean every interval must have points

Per current documentation, Datadog splits the window into smaller buckets. Minute-based windows use 1-minute buckets; hour-based windows use 10-minute buckets. A window counts as full when the earliest bucket has at least one point and total empty buckets do not exceed three. If unmet, the evaluation is canceled and monitor state stays unchanged. [Full window rules](https://docs.datadoghq.com/monitors/types/metric/#data-window)

Examples derived from the rule for a 2-hour window consisting of twelve 10-minute buckets:

| Scenario | Earliest bucket | Total empty buckets | Passes full window rule? |
|---|---|---:|---|
| A | Has data | 0 | Yes |
| B | No data | 1 | No |
| C | Has data | 3 | Yes |
| D | Has data | 4 | No |

This table only evaluates the data condition, not whether the outcome is Alert or OK. If Scenario C passes the rule, the calculation and threshold still determine the appropriate state.

The rule also shows "full" is not equivalent to "missing zero samples." Do not use the option name to claim every minute, every host, or every request was observed. The condition applies to the query and group's data under the monitor's evaluation mechanics.

### 4.3. Skipped does not mean OK

If an evaluation is canceled due to failing the full window condition, there is no new conclusion that the system is normal. The monitor can retain its prior state. With sparse data, this can make an old state persist longer than expected.

Example:

```text
Previous run: group was Alert.
Current run: window fails full window condition.
Invalid conclusion: current run confirmed the group recovered.
Must check: skipped evaluation, missing data, or another missing-data rule?
```

Similarly, a monitor sitting at OK that is not evaluated in subsequent windows does not prove the service remains healthy. Inspect source data and real evaluation runs when investigating. [Sparse metrics and monitor state](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

### 4.4. When to consider requiring a full window

A regularly reporting metric with a clear cadence and a calculation needing stable coverage is a candidate to consider. Still, check behavior during collector restarts, new group creation, or brief source interruptions.

For sparse or irregularly backfilled metrics, requiring a full window can cut down useful evaluations. Datadog advises considering `Do not require` for sparse or delayed metrics while tuning window and evaluation delay to the root cause. [Adjusting evaluation for delayed or sparse metrics](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/)

Do not enable full window as a blanket defense against all false alerts. If the issue is a metric sent in wrong units, too low a threshold, or wrong group scope, a data-coverage rule will not fix those flaws.

## 5. Three Options Work Together Without Replacing One Another

You can picture a single evaluation run through the following logical questions. This is an explanatory model, not a claim of Datadog's internal implementation order:

```mermaid
flowchart TD
    A[Evaluation time T] --> B[Determine window via W and evaluation delay]
    B --> C[Identify groups in scope]
    C --> D{New group still within new group delay?}
    D -->|Yes| E[Do not evaluate group yet per option]
    D -->|No| F{Require full window enabled?}
    F -->|No| H[Evaluate valid data per query]
    F -->|Yes| G{Window passes fullness rule?}
    G -->|No| I[Skip evaluation due to window condition]
    G -->|Yes| H
    H --> J[Compare threshold and update state per config]
```

A cloud metric arriving late for a long-running group calls for looking at evaluation delay; adding new group delay may have no effect on that issue.

A container emitting fast yet exhibiting unusual startup behavior calls for looking at new groups and startup; shifting every group's window backward can delay detecting failures on already stable containers.

A metric with only a few event points across hours calls for looking at sparse data and full window; delaying data does not turn eventless intervals into populated buckets.

### 5.1. Do not add the three values into a fixed wait time

Suppose a configuration has a 5-minute window, 2-minute evaluation delay, and 2-minute new group delay. You cannot conclude with certainty that every alert appears after exactly 9 minutes.

Questions to verify individually:

- Is this group genuinely new or already existing?
- Where inside the sliding window did the incident begin?
- Have anomalous points pushed the calculation past the threshold yet?
- Was data available when the monitor evaluated?
- Did the window pass the full window condition if enabled?
- How are evaluation frequency and recovery conditions applied?

Detection time is the outcome of this entire chain. Measure it on representative scenarios rather than using a single summed number to promise response time.

### 5.2. Example configuration containing all three fields

With an existing metric and groups in a learning environment, an illustrative query is:

```text
avg(last_5m):avg:learning.worker.busy_pct{env:lab} by {host} > 80
```

The corresponding options section can be written as:

```json
{
  "options": {
    "evaluation_delay": 120,
    "new_group_delay": 120,
    "require_full_window": false
  }
}
```

This is purely an explanatory configuration snippet, not a full monitor creation payload. The metric name is invented and does not exist automatically in an account. Values 120 and 80 are illustrative; choose them according to real environment data sources, startup, and goals.

Read this configuration as three independent intentions: shift the data window back 120 seconds; give new groups a separate wait time; do not impose a full-window condition before evaluating the metric. Other behaviors such as missing data, recovery, or notifications still must be designed.

## 6. Choosing Settings Based on Data Characteristics

The following table is a reasoning guide, not a mandatory set of defaults:

| Observed characteristic | Option to examine first | What must be verified |
|---|---|---|
| Existing group, data often arrives late | Evaluation delay | How late do old-timestamp points become available; is detection delay acceptable? |
| New group has startup differing from steady state | New group delay | Which groups are truly new; how long does startup last; what catches startup failure? |
| Metric emits regularly and calculation needs steady coverage | Require full window | Does window pass the rule during normal ops, restarts, and data loss? |
| Metric emits only when events occur | Do not require full window, then check data meaning | Does no points mean no events or a stopped emitter? |
| Large rollup relative to window | Rollup, window, and delay | Do buckets complete and is at least one valid bucket available to evaluate? |
| Data appears on dashboard yet monitor does not evaluate | Scope, group, timing, and fullness | Is the dashboard showing a different dataset or calculation? |
| Alerts vanish after setting a very large delay | Data freshness and masked impact | Is the monitor looking so far back that it misses current response needs? |

Multiple causes can coexist. For example, a cloud metric might both arrive late and emit only on errors. There, evaluation delay addresses availability timing; `require_full_window=false` helps avoid skipping sparse windows; missing-point policy still must be clarified separately.

Do not infer that a source is naturally sparse just from one empty window. The source might be meant to emit regularly and currently be broken. The data contract must specify whether 0 is sent when idle, expected cadence, and where timestamps are assigned.

## 7. Investigating Why a Monitor Evaluates Differently Than Expected

When seeing "the chart has points yet the monitor didn't alert" or "errors stopped yet the monitor hasn't recovered," walk from source data to evaluation conditions. Do not change all three options at once, as it makes it hard to tell which change worked.

### Step 1: Pin down the exact timestamp and group under investigation

Record one specific evaluation run:

```text
Monitor:
Group:
Evaluation time and timezone:
Window:
Saved evaluation delay:
Saved new group delay:
Saved require full window:
Prior and post state:
```

Read the saved values on the monitor, not just suggested values shown in the edit UI. Cloud metric delay docs note that suggested delay values in Edit are not saved until Save is clicked; you can inspect exported JSON to confirm `evaluation_delay`. [Verify saved delay for cloud metrics](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/)

### Step 2: Compute the exact data window

If evaluated at 12:00 with a 5-minute window and 2-minute delay, reconcile 11:53–11:58. Do not look only at the five minutes ending at 12:00 and conclude the monitor skipped points.

With evaluation delay, times on the evaluation graph and historical data do not align one-to-one if you compare identical x-axis positions without accounting for the shift. Datadog advises watching for this difference when comparing history and evaluation graphs. [History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/)

If an error point appeared just after 11:58, it does not yet sit inside this illustrative evaluation's window. That differs from a point already inside the window timewise yet unavailable due to late ingest.

### Step 3: Check group membership and group age

Inspect tags used in `group by`. A target that just changed hostname or pod name sits in a different group. A process restart within the same group may not trigger new-group waiting the way you expect.

Record "when the monitor recognized the new group" from observable evidence rather than treating boot time in another system as conclusive proof. If data is insufficient to tell, mark that as unverified.

### Step 4: Check post-query data, not only source points

Filters, grouping, rollup, arithmetic, and gap handling can all affect the evaluated point set. A dashboard showing a continuous line does not prove the source emitted every real point in that same window.

Rollup divides data into time buckets; a bucket may still be incomplete at evaluation time. Datadog docs note rollups align to UNIX time rather than necessarily query start/end boundaries, so mismatched rollup and window can cause No Data. [Rollup and No Data](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

If the query uses a division formula, inspect both numerator and denominator. One missing or late component can make the result invalid even while the other component has points. Adding delay can help when arrival skew is the cause, yet does not guarantee a non-zero denominator.

### Step 5: Determine whether evaluation actually ran

Distinguish at least three cases:

| Case | Interpretation |
|---|---|
| Valid evaluation result below/above threshold | That run did not satisfy the alert condition |
| Evaluation skipped due to data or group condition | No new conclusion from that run |
| Evaluation handled missing data per config | Read the missing-data policy and corresponding state |

Only afterward check state transitions and notifications. Receiving no message may stem from no state transition, muting, missing recipients, or delivery failure. The three timing options in this lesson do not fix notification delivery issues.

## 8. Two Comparison Scenarios

### Scenario A: late cloud metric on an existing group

Group `database-prod` has existed for a long time. Metric timestamps say 10:00 yet points typically become queryable several minutes later; the monitor uses a near-present window and often lacks the trailing portion.

Investigation path:

1. Verify latency between timestamp and queryability across multiple points.
2. Identify whether the source uses a crawler or another collection path.
3. Test a justified evaluation delay and re-check the shifted window.
4. Check whether requiring a full window skips windows because the source remains sparse.
5. Measure detection and recovery times after adjustment.

New group delay is not the first choice because the group already exists. Extending new-group wait time does not explain late data on an existing group.

Outcomes to record should not just be "No Data stopped," but "the monitor evaluates the right data window and still catches incidents within required time."

### Scenario B: new worker has high startup busyness, fast metrics

Application metrics emit promptly; each new host reports brief high busyness and then settles. Grouping by `host` alerts during normal scale-out events.

Investigation path:

1. Verify startup load is normal and causes no unacceptable service loss.
2. Check whether the grouping dimension matches the new target.
3. Choose a test new group delay fitting actual startup duration.
4. Check how many startup points still sit inside the window once delay expires.
5. Verify how a worker that never becomes ready would be detected.

There is no need to shift windows backward for every host just because new hosts start up. Adding a large global evaluation delay could also delay catching real failures on already running hosts.

These two scenarios show the same symptom ("noisy alerts") can require completely different adjustments. Find the cause before increasing wait times.

## 9. Practice: Comparing Predictions Against Actual Evaluations

Use a learning environment, existing history, or a controlled synthetic source. The exercise does not require causing production outages, modifying monitors protecting real systems, or sending tests to on-call channels.

### 9.1. Prepare a data source profile

Pick a metric and record:

```text
Metric name and unit:
Data type and behavior when no events occur:
Timestamp assignment source:
Expected emission frequency:
Observed latency:
Tags used for filtering and grouping:
Expected startup of a new group:
```

If no real metric is available, use a table of timestamps, values, and availability times to compute on paper. Label it clearly as a simulation; do not treat hand calculations as verified behavior in a Datadog account.

### 9.2. Test evaluation delay in isolation

Hold metric, threshold, window, grouping, and other options constant. Compare delay 0 against a justified test value.

For at least three evaluation times, fill in:

| Evaluation time | Delay | Window start | Window end | Points available at evaluation | Prediction |
|---|---:|---|---|---|---|
| T1 | 0 | T1 − W | T1 | Record from source | Unfilled |
| T1 | D | T1 − D − W | T1 − D | Record from source | Unfilled |
| T2 | D | T2 − D − W | T2 − D | Record from source | Unfilled |

Test both when errors begin and after recovery. Use the same timezone throughout the table.

### 9.3. Test new group delay in isolation

Pick one new group and one existing group. Predict which group is affected by the option; then reconcile against observable data and evaluation runs.

If you only have historical data from existing groups, do not conclude that changing new group delay is verified. Record the limitation: no representative new group was available to test.

### 9.4. Test require full window in isolation

Pick one steady window and one gapped window. For a 2-hour window in simulation, split into twelve 10-minute buckets and check the earliest bucket along with total empty buckets.

Compare:

- Does the window qualify as full?
- If qualified, does the calculation cross the threshold?
- If unqualified, how should the prior state be interpreted?
- When turning off full-window requirement, are the remaining points meaningful enough for the alert goal?

In the UI, pay attention to `Require` and `Do not require` phrasing. If managing config via API, read back the saved Boolean rather than inferring from checkbox position or memory of a previous selection.

### 9.5. Record the final decision

```text
Problem to address:
Evidence of late data / startup / sparse data:
Window and aggregator:
Chosen evaluation delay and rationale:
Chosen new group delay and rationale:
Require full window and rationale:
Missing-data handling:
Detection test results:
Recovery test results:
Limitations or untested scenarios:
```

Evaluate the lab by your ability to explain which data range the monitor inspects, which groups are evaluated, and why an evaluation might be skipped. A single successful test notification does not verify all three.

## 10. Misconceptions to Avoid

| Claim | Accurate understanding |
|---|---|
| A 5-minute delay extends the window by 5 minutes | Evaluation delay shifts the window backward; window length is a separate setting |
| New group delay applies after every restart | It depends on group identity and whether the group is truly new per monitor rules |
| Once new group delay ends, all startup points leave the window | Startup data can still remain within the evaluated range |
| Full window means every point must breach the threshold | It is a data eligibility condition; thresholds and aggregators are separate |
| Full window means not a single sample is missing | Datadog uses specific bucket rules, not just the option's name |
| Turning off full window auto-fills gaps with 0 | No; check missing-data handling and transformations separately |
| Skipped evaluation means the system is OK | No new conclusion comes from a skipped run; check state and data |
| Historical chart has points so the monitor saw them earlier | Points may have arrived late with old timestamps |
| Raising all delays always makes monitors better | It can slow detection and recovery or create blind spots |

Pick `evaluation_delay` based on when data becomes available, `new_group_delay` based on group lifecycle, and `require_full_window` based on metric coverage characteristics. When all three decisions have their own evidence and are tested for both failures and recovery, monitor behavior becomes far easier to explain in operations.
