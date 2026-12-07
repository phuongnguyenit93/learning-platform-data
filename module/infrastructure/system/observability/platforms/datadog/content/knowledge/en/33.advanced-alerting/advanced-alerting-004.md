# Forecast Monitors and Predicting Threshold Crossings

A volume using 57% capacity may not need urgent action yet. However, if usage keeps climbing and risks crossing an operational limit over the next few days, the operations team needs early warning to have time to expand capacity, adjust retention, or reduce writes.

Forecast monitors in Datadog use past data to project future behavior, then compare the forecast band against a threshold within a chosen future interval. Their value lies in lead time to prepare action, along with the ability to explain why the current projection warrants review.

This lesson guides choosing signals, reading forecast bands, selecting algorithms and lookahead horizons, and checking crossing conditions. Metrics, numbers, and example configurations are for learning purposes; they are not forecasts executed on your system.

After this lesson, you can:

- Distinguish a current threshold breach from a risk of crossing a threshold in the future.
- Read alert conditions based on forecast band edges.
- Choose `linear` or `seasonal` based on data characteristics.
- Understand the roles of `history`, `model`, `deviations`, `interval`, and forecast horizon.
- Write forecast queries with the right `min`/`max` direction and operator.
- Re-check forecasts after load, capacity, or collection changes.
- Tie alerts to concrete operational lead times and actions.

## 1. What Question Does a Forecast Monitor Answer?

A threshold monitor might ask: "Is current volume usage above 85%?"

A forecast monitor adds a time question: "Given current data and the model in use, does the forecast band touch 85% within the next three days?"

Datadog supports forecasting for metrics with trends or repeating patterns, aimed at spotting risk before actual values hit the threshold. [Forecasts Monitor](https://docs.datadoghq.com/monitors/types/forecasts/)

| Component | Example to specify |
| --- | --- |
| Target | Each archive storage volume |
| Quantity | Percentage of capacity used |
| Operational threshold | 85% as decided by the team |
| Lookahead horizon | Three days |
| Behavior to forecast | Upward trend or usage cycle |
| Action | Check growth source, prepare capacity or retention changes |
| Time required to act | Time for verification, approval, rollout, and validation |

A forecast is not a promise that a volume will definitely fill at one exact timestamp. It is information for making decisions under uncertainty.

### 1.1. An Alert Can Be Valid While the Present Is Still Safe

If an alert looks across the next three days, a current value below threshold can be completely appropriate. Do not look only at the latest actual point and conclude the forecast monitor is firing falsely.

Inspect the future band, horizon, threshold, and resource group. If the band touches the threshold per the rule, the alert reflects projected risk.

### 1.2. Projections and Responses Must Connect

A two-hour advance alert helps little if safe expansion takes a full day. A three-month advance alert can lack value if data patterns change completely every week.

Operations teams must pick a lookahead horizon tied to their ability to act. Datadog's writing on alert design also highlights using forecasts to gain remediation lead time before hitting limits. [Rethinking Alert Design with Predictive Factors](https://www.datadoghq.com/blog/engineering/rethinking-ux-for-ai-driven-alerting/)

## 2. Reading the Forecast Line and Uncertainty Band

### 2.1. Observed Data vs. Forecasted Data

A forecast graph should generally be read in two parts:

- Historical data: observed values.
- Future portion: model-predicted values, paired with a band representing variability or uncertainty.

Do not mix the forecast line into measured figures when reporting incidents. Saying "the volume reached 89%" differs from "the upper bound of the forecast band reaches 89% within the next three days."

### 2.2. Band Edges Are What Compare Against the Threshold

Datadog states that forecast monitors trigger when the edge of the confidence bounds crosses the threshold within the selected future window. [Metric Monitor — Forecast](https://docs.datadoghq.com/monitors/types/metric/#choose-the-detection-method)

Illustrative example for volume usage percentage:

| Timepoint | Reference forecast line | Upper edge of band |
| --- | --- | --- |
| Present | Measured value 57% | Not used as a future value |
| After one day | 63% | 76% |
| After two days | 69% | 82% |
| After three days | 75% | 89% |

The threshold is 85%, horizon is three days. The reference line has not reached 85%, yet the upper bound hits 89%. An upward-crossing monitor can alert based on that bound.

Numbers in the table are created by the lesson. They illustrate how to read the condition, not an exact simulation of a Datadog algorithm.

### 2.3. Wide Bands Must Be Interpreted by Action

A wide band can reflect lower forecast certainty or volatile data. When the band edge reaches the danger zone, the team may need to check early even if the central scenario has not crossed.

That does not mean every such alert requires immediate capacity expansion. The first response can be verifying the trend, inspecting write sources, and evaluating options.

Do not derive an exact failure probability from a `deviations` number. Statistical assumptions and real load behavior do not guarantee a simple operational incident probability.

### 2.4. Increasing Deviations Can Make Alerts Fire Earlier

`deviations` controls the width of the forecast band. [Algorithms — Forecast](https://docs.datadoghq.com/dashboards/functions/algorithms/#forecast)

Holding the forecast constant and widening the band:

- For an upward-crossing condition, the upper edge may touch the threshold sooner.
- For a downward-crossing condition, the lower edge may touch the threshold sooner.

This follows directly from the monitor checking band edges. Therefore, do not assume "raise deviations to get fewer alerts" when tuning forecasts. Check preview for the exact condition.

## 3. Choose Meaningful Metrics to Forecast

| Signal type | Usage to consider | Conditions to check |
| --- | --- | --- |
| Steadily rising used capacity | Forecast reaching reserve threshold | Cleanup, retention, resizes, and hard limits |
| Steadily falling free capacity | Forecast dropping below reserve level | Comparison direction and byte units |
| Load with daily or weekly cycles | Forecast upcoming peaks | Sufficient cycles and load still representative |
| Backlog with steady growth trend | Forecast exceeding actionable level | Write and processing rates can shift abruptly |
| CPU with erratic short spikes | Use caution | Is the signal predictable with enough time to act? |
| Counter rising since startup | Fix data model first | Resets and quantity meaning |
| Rare, sporadic errors | Usually hard to forecast directly | Cadence, zeros, and more fitting actions |

A query producing an upward slope is not enough proof that the line should be extrapolated. For instance, a cumulative counter since process start rises steadily yet resets on restart; a forecast reaching a large counter number means nothing about risk.

### 3.1. Thresholds Must Be Meaningful Quantities

85% used may be a level to start taking action, not the exact point where the system inevitably breaks. Thresholds should reflect agreed reserves, performance limits, or operational policy.

If using "20 GiB free space left," know whether 20 GiB covers write rates and remediation lead time. The same 20 GiB means very different things for a small, lightly written volume versus one ingesting tens of GiB per hour.

### 3.2. Check Both Relative and Absolute Quantities

Percentages help compare resources of different sizes. Free bytes help assess actual headroom and consumption speed.

An 80%-used 100 GiB volume and an 80%-used 10 TiB volume do not have the same remaining time under identical write rates. Pick the forecasted metric by question, then pair supplementary metrics for investigation.

### 3.3. Group By an Actionable Unit

For storage, grouping by `host` and `volume` can fit better than averaging all volumes across a cluster. An overall average can hide a single volume growing fast or nearly full.

However, group identity must be stable and carry suitable history. A new volume or changed mount name does not inherit the old volume's data just by serving the same function.

## 4. Linear and Seasonal

### 4.1. Linear for Trends Without Seasonal Modeling

`linear` fits when increases or decreases are relatively steady and have no repeating pattern requiring explicit modeling.

Datadog offers three models for linear:

| Model | General reaction behavior |
| --- | --- |
| `default` | Considers recent trends while dampening noise |
| `simple` | Robust linear regression over the used history |
| `reactive` | Tracks recent behavior more sensitively, more affected by short peaks or troughs |

These options govern reactions to level shifts and trend changes. [Forecasts Monitor — Linear Models](https://docs.datadoghq.com/monitors/types/forecasts/#algorithms)

For example, a volume previously grew 1 GiB/day, yet grew 20 GiB/day over the last three days. A slow-reacting model may keep looking too heavily at the old period; an overly reactive model may extrapolate a short import burst into a long-term trend.

No model is always right. Review real system change scenarios.

### 4.2. Linear `history` Selects Past Data

`history` specifies how much past data linear forecasting uses, such as three days or one week in supported syntax.

| Shorter history | Longer history |
| --- | --- |
| Reflects recent shifts quickly | Adds context and observation points |
| Easily dominated by brief swings | Can blend non-representative periods |
| May miss longer rhythms | Can make recent shifts have less influence |

One week of data is not always better than three days. If retention policy just changed or a volume was resized, verify whether pre- and post-change history still represent the same mechanism.

### 4.3. Seasonal for Repeating Patterns

`seasonal` supports `hourly`, `daily`, and `weekly` cycles. Forecasts documentation requires at least two historical cycles and can use up to six cycles for forecasting. [Forecasts Monitor — Seasonal](https://docs.datadoghq.com/monitors/types/forecasts/#algorithms)

| Seasonality | Minimum history under the two-cycle rule |
| --- | --- |
| Hourly | Two hours |
| Daily | Two days |
| Weekly | Two weeks |

This is a minimum prerequisite, not a guarantee of good data. Two weeks filled with gaps, tag changes, or architecture shifts may not represent the coming week.

If load differs clearly between weekdays and weekends, `daily` may fall short. Choosing `weekly` requires corresponding history for the exact group.

### 4.4. Do Not Use Seasonality as a Decorative Label

An application running an hourly job does not guarantee the watched metric has a stable hourly cycle. The job might emit no points between runs, or vary wildly in volume per run.

Observe the data, emission cadence, and business mechanics before choosing. If you cannot explain the trend or repeating rhythm in source data, forecasting can yield bands hard to act upon.

## 5. Forecast Horizon and Lead Time to Prepare

The forecast horizon is the future interval inspected, such as the next three days. It differs from history used to learn trends and differs from monitor evaluation frequency.

### 5.1. Choose Based on Action Lead Time

Illustrative design calculation:

```text
Verify situation:            2 hours
Prepare and approve:         6 hours
Execute change:             12 hours
Validate and buffer:        10 hours
Total time needed:          30 hours
```

A team might choose a horizon longer than 30 hours for margin, then check forecast quality across that span. This is a team-run process analysis, not a mandatory Datadog formula.

If action can only occur during business hours, include schedule wait times. An alert on Friday evening and one on Monday morning can have very different practical action lead times.

### 5.2. Longer Horizons Expand the Scope of Risk Checked

Suppose the upper bound crosses the threshold after four days:

| Horizon | Interpretation |
| --- | --- |
| Two days | Crossing point sits outside the inspected span |
| Five days | Crossing point sits inside the inspected span |

Lengthening the horizon brings more crossing scenarios into the condition. At the same time, farther projections must be read more cautiously as there is more opportunity for system mechanics to change.

### 5.3. Horizon Does Not Mean "Wait Until the End to Check"

A monitor with a three-day horizon does not wait three days after creation to start working. At every evaluation, it examines the forecast for the future interval starting from that evaluation.

A crossing can occur at any relevant position within the horizon according to the chosen `max` or `min`. With `seasonal`, a mid-horizon peak can matter even if the value at the end of the horizon sits below threshold.

### 5.4. Early Planning vs. Urgent Needs Can Differ

A team may need:

- An alert days ahead for capacity planning.
- An urgent alert when actual values enter a danger zone.

Express both purposes clearly with suitable monitors or workflows. Forecasts are not guaranteed to catch every sudden jump; thresholds on current data still play a distinct role.

## 6. Simple Calculations for Sanity Checking

### 6.1. Central Estimate Using a Linear Trend

Suppose a volume is at 57% used, growing roughly 6 percentage points per day. Threshold is 85%.

```text
Distance left to threshold = 85 - 57 = 28 percentage points
Time at steady trend = 28 / 6 ≈ 4.67 days
```

That is a central estimate assuming constant velocity. It does not yet account for the uncertainty band or specific algorithm.

If a three-day-horizon forecast monitor alerts because its upper bound touches 85%, that does not contradict the 4.67-day central estimate. The two readings examine different quantities.

### 6.2. With Free Capacity

Suppose 160 GiB remain and minimum reserve is 40 GiB. Illustrative steady drop rate is 30 GiB/day:

```text
Time to reserve level
= (160 - 40) / 30
= 4 days
```

Do not divide 160/30 and use the result for the same 40 GiB threshold decision. That division asks time to zero, not time to reserve.

### 6.3. Assumptions That Can Break Estimates

- Retention periodically deletes data.
- A one-off import is about to finish.
- Capacity changes.
- Write rates grow with users.
- Log rotation is broken or gets fixed.
- Data only fills during specific hours of the day.
- Resources change workloads or roles.

Hand calculations help spot implausible forecasts, yet do not replace models or ignore real system mechanics.

## 7. Reading Forecast Queries in the Right Direction

### 7.1. Two Fundamental Directions

According to Datadog documentation:

| Goal | Outer aggregator | Operator |
| --- | --- | --- |
| Forecast rising above threshold | `max` over `next_*` | `>=` |
| Forecast falling below threshold | `min` over `next_*` | `<=` |

`query_window` in a forecast structure is a future interval, such as `next_3d`. `history` and `model` apply to `linear`; `seasonality` applies to `seasonal`. [Forecasts Monitor — API Query](https://docs.datadoghq.com/monitors/types/forecasts/#api)

Do not change `next_*` to `last_*` out of habit from threshold queries. Nor apply another monitor type's `query_window` meaning to this structure.

### 7.2. Example: Forecasting Usage Percentage

Suppose GAUGE metric `lab.storage.used_pct` has a defined contract:

- Values from 0 to 100.
- One representative measurement per host and volume.
- `env` and `role` tags present on data.
- Volumes used for archive storage.
- Recent weekly history checked.

```text
max(next_3d):forecast(
  max:lab.storage.used_pct{env:prod,role:archive} by {host,volume},
  'linear',
  2,
  interval=3600,
  history='1w',
  model='default'
) >= 85
```

The query is wrapped for readability; when entering it, follow syntax accepted by the editor. This is a design example, not an already-created monitor.

### 7.3. The Two `max` Keywords Have Different Jobs

In the query:

- `max:` in the metric query aggregates matching source series within the same group.
- `max(next_3d)` inspects the upward-projected level across the future window.

If each host-volume only has one source series, the inner `max` may not alter that value. If multiple sources emit, understand why multiple series exist and what aggregation is right.

Do not use inner `max` to hide an unverified tag model or duplicate data.

### 7.4. Example: Forecasting Free Bytes

With GAUGE metric `lab.storage.free_bytes`, threshold 20 GiB:

```text
min(next_3d):forecast(
  min:lab.storage.free_bytes{env:prod,role:archive} by {host,volume},
  'linear',
  2,
  interval=3600,
  history='1w',
  model='default'
) <= 21474836480
```

20 GiB = 20 × 1,024³ bytes. Keep units consistent in the threshold; auto-converting labels to GiB on a chart does not automatically make the query use a threshold of 20 bytes.

### 7.5. Read Options Alongside the Query

When managing via API, thresholds in `options` must align with the query and warning/recovery goals. Do not copy just the forecast string while ignoring state and missing-data settings.

A controllable approach is creating and checking via the UI, then exporting JSON as the configuration baseline per Datadog guidance. A query snippet in this lesson is not a full request body and does not configure notification targets.

## 8. History, Rollup, and Data Quality

### 8.1. History Needs the Same Mechanics as the Projected Future

Forecasting extrapolates from observed behavior. If the system just changed how it operates, older data can be less representative.

Changes requiring re-evaluation:

| Change | Impact to check |
| --- | --- |
| Volume resize | Percentage drops even though used bytes did not |
| Retention change | Growth slope and deletion cycles change |
| Workload shift | Write rate or cadence differs |
| Log level change | Write volume can surge sharply |
| Added batch import | Short-term trend may not persist |
| Metric or tag change | Changes queried series and history |
| Collection pipeline fix | Observed level changes even if system did not |

No fixed history length fits after every change. Review the model, pre/post data, and forecasting question.

### 8.2. Rollup Is a Resolution Choice

`interval` in a forecast query is the rollup bucket length in seconds. Larger buckets can dampen noise yet also obscure brief swings.

For instance, a one-hour interval might suit multi-day capacity trends in one scenario, yet fail to reflect a multi-minute write burst capable of filling a volume rapidly.

Do not treat the lesson's `interval=3600` example as a default for every metric. Check event duration of concern, emission cadence, and horizon.

### 8.3. Sparse Data Must Be Identified

A line connecting a few points can create an illusion of continuous data. Check timestamps or point display modes to see how frequently the source emits.

Datadog provides guides for inspecting sparse data and reviewing full window, evaluation delay, or schedules based on source traits. [Monitoring Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitoring-sparse-metrics/)

Filling or interpolating adds assumptions to missing intervals. It does not turn unobserved intervals into confirmed historical activity.

### 8.4. Missing Data Must Not Arbitrarily Become Zero

For `used_pct`, turning missing data into 0 can make space look fuller-free than it is. For `free_bytes`, turning it into 0 can make space look immediately exhausted.

The exact same zero-fill action pushes two metrics in opposite risk directions. Only use zero when it is valid per the data contract.

If data or history is insufficient, forecasts may not evaluate as desired. Read that state alongside the NO DATA policy; it does not prove the resource is safe. [Troubleshooting No Data — Forecast History](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/#insufficient-historical-data-anomaly-and-forecast-monitors)

### 8.5. Data Delay and Future Horizon Are Two Different Things

Evaluation delay assists late-arriving sources by shifting the evaluated data range backward per configuration. Horizon specifies the future span to forecast.

If a source typically lags by many minutes, weigh how stale signals affect decisions. A long horizon does not fix late data, and delay does not make a model foresee an event absent from history.

## 9. Seasonal Forecasts and Mid-Horizon Peaks

### 9.1. Forecasts Are Not Always Straight Lines

A service with high daytime load and low nighttime load can yield a forecast with multiple peaks and troughs. Crossing conditions must examine the entire horizon in the target direction.

Example:

| Future point | Forecast level in illustrative band |
| --- | --- |
| Day 1 morning | Upper peak hits 88% |
| Day 1 night | Drops to 50% |
| Day 2 morning | Upper peak hits 90% |
| End of Day 2 | Drops to 55% |

If the threshold is 85%, looking only at the end of Day 2 (55%) misses actionable peaks.

### 9.2. Daily and Weekly Need the Right Usage Rhythm

`daily` learns time-of-day patterns. `weekly` captures differences across days of the week.

For instance, a Monday batch much larger than other days may not be represented well using only a daily cycle. Test `weekly` across sufficient history and key peaks.

### 9.3. Time Zones and Daylight Saving

Daily or weekly seasonal forecasts have options related to time zones and daylight saving per Forecasts documentation. Configure for the system's operating rhythm, not inferred from a viewer's display time zone.

A global service can overlap multiple local rhythms. When splitting groups by region, check each group's history and operational ownership; do not add dimensions merely to make lines look smoother.

### 9.4. Special Schedules Not Yet in the Data

An upcoming campaign, planned data ingestion, or major customer onboarding may not appear in history.

Forecasting cannot automatically know all those plans. Supplement with team-built capacity reviews or scenarios. Do not treat a model not yet forecasting a crossing as a safety sign-off for unprecedented new load.

## 10. Warning, Alert, and Recovery on Forecasted Values

### 10.1. Forecast Thresholds Still Carry Metric Units

With `used_pct` from 0 to 100:

```text
Warning: 75
Critical: 85
Critical recovery: 80
Warning recovery: 70
```

These are examples of levels evaluated against the forecast query, not automatically equal to current measured values.

If the forecast within the horizon hits 85, the monitor can ALERT even while current `used_pct` is 57. When the forecast updates and no longer meets the condition, recovery must be checked against the corresponding settings.

### 10.2. Good Current Values Are Not Enough to Explain Recovery

If an action frees space yet rapid write growth persists, the forecast may still project a threshold crossing within the horizon.

Conversely, current usage may barely drop yet growth slows or flattens, altering the forecast. Check both actual data and the forecast segment when confirming monitor recovery.

### 10.3. Forecasts Update as New Data Arrives

Today's forecast can differ from yesterday's due to fresh data, history window, or model updates. During handover, record the timestamp when the forecast was viewed.

Saying "will hit threshold in three days" needs the context "according to the forecast at what time." Do not mix an old forecast with a new configuration and treat them as the same result.

### 10.4. Avoid State Transitions from Boundary Noise

If a forecast repeatedly crosses in and out of the condition, check:

- Is recent data noisy or incomplete?
- Is the model overly sensitive to a brief write burst?
- Is history still representative?
- Is the horizon too far out relative to signal stability?
- Is the recovery threshold operationally meaningful?
- Does rollup hide or amplify unintended fluctuations?

Do not simply raise thresholds until messages stop. Document which risks you accept ignoring when changing settings.

## 11. Workflow for Creating a Verifiable Configuration

### Step 1: Lock Threshold and Action

Write clearly:

```text
If the forecast shows an archive volume risks hitting 85%
within the next three days, the storage team will verify growth sources,
evaluate retention, and prepare measures per the runbook.
```

The 85% level is hypothetical. Real teams must confirm reserves, performance, and related constraints.

### Step 2: Confirm Source Query

Verify metric, unit, scope, and `group by`. Check for duplicate series, missing tags, or volumes outside the intended scope.

For percentages, verify 0–1 vs. 0–100 scale. For bytes, distinguish GiB and GB if using conversion constants.

### Step 3: Inspect History

Select history with sufficient observations and explainable rise/fall mechanics. Note resizes, cleanups, deployments, or load shifts.

If using `seasonal`, check at least two cycles of the exact group, then inspect quality across more cycles when possible. Minimum prerequisites do not replace data evaluation.

### Step 4: Choose Algorithm and Sensitivity

Try `linear` for steady trends; try `seasonal` when repeating rhythms matter.

For `linear`, compare `default`, `simple`, or `reactive` across suitable periods. Keep other factors constant when comparing so you know which model creates differences.

### Step 5: Choose Horizon, Bounds, and Threshold

Horizon must provide enough lead time to act. Bounds express risk width across the band. Threshold must match units and reflect the boundary of concern.

Read preview by upper or lower bound, not just the reference line. Check whether crossings occur mid-horizon or at the end.

### Step 6: Test Missing Data and Abrupt Shifts

Test silent sources, new volumes, resizes, and brief load bursts in learning data or available historical periods.

Do not fill a production volume just to test a monitor. Use test metrics, design tables, and observed historical segments to verify logic.

### Step 7: Prepare Notification and Handover

Notifications must include resource group, horizon, threshold, forecast direction, and first action. Link to a properly scoped dashboard and a team-maintained runbook.

Creating real monitors and sending notifications must occur in authorized environments with approved permissions and targets.

## 12. Operational Scenario: Fast-Growing Archive Volume

### 12.1. Initial Observation

An archive volume is at 57% used. The team receives a forecast alert because the forecast band's upper bound reaches 85% within the next three days.

A current-value threshold monitor at 85% has not fired. Both monitors answer different questions and can both be working properly.

The on-call responder records:

```text
Time forecast viewed: 09:00, record date and time zone.
Group: host archive-01, volume data.
Current measured value: 57%.
Horizon: three days.
Critical threshold: 85%.
Reason for forecast alert: upper band edge hits threshold within horizon.
```

Identifiers are illustrative only.

### 12.2. Verify the Source of Growth

Check:

| Supplementary data | Question |
| --- | --- |
| Used bytes and total bytes | Did percentage change due to capacity? |
| Write throughput | Did write velocity genuinely increase? |
| Data or log type | Which category drives the growth? |
| Retention and cleanup | Are deletion cycles running properly? |
| App changes | Did a deployment increase logging or exports? |
| Job schedule | Is a batch import about to conclude? |

Forecasting signals data-projected risk, while these steps identify the appropriate action.

### 12.3. Distinguish Three Causes

**Case A: Log level increased due to an unintended config change.**

Log levels may need adjustment per process, verifying impact and confirming the new write rate. Do not expand capacity as the sole response if the cause is unnecessary data.

**Case B: Valid data volume growing long-term.**

Capacity planning, storage optimization, or approved policy changes may be needed. Forecasting buys preparation time, yet choosing a solution still depends on system constraints.

**Case C: Short import batch ending soon.**

Check progress and remaining volume. A `reactive` model might be extrapolating a temporary rate. Still, do not ignore the alert if the volume could cross the limit before the import completes.

### 12.4. After Resizing

Suppose capacity grows and `used_pct` drops sharply. Pre- and post-change data have a step change due to the denominator.

Confirm:

- Filesystem and applications can use the new capacity.
- `total` and `used` metrics reflect accurately.
- How old trends still affect the current forecast.
- Whether `history` and `model` remain appropriate.
- Whether the current threshold still retains reserve meaning.

A percentage drop does not automatically prove the change succeeded across every layer.

### 12.5. After Cleanup

Cleanup lowers used bytes, yet if the fast growth source persists unchanged, the horizon can contain a crossing point again after some time.

Evaluate effectiveness:

```text
Amount freed:
Growth rate post-action:
New forecast at recorded time:
Remaining time to fix root cause:
Follow-up work and owner:
```

Do not mark the incident resolved just because one cleanup temporarily turned the monitor OK.

## 13. Evaluating Forecast Quality and Alert Value

### 13.1. Save Decisions by Timestamp

To evaluate a forecast, you need to know what it showed at decision time. A line recomputed today does not necessarily match what appeared last week.

Record:

- Forecast timestamp.
- Query and configuration.
- Resource group.
- Horizon and threshold.
- Current value, band, and crossing area.
- Action taken.
- Subsequent observed outcome.

If your evidence-retention workflow supports snapshots or config logs, use organization-approved tools. Do not assume Datadog automatically archives every forecast version in your preferred format.

### 13.2. Validate Chronologically Without Using Future Data

A sound test separates:

1. Data existing prior to the forecast timestamp.
2. Outcomes after that timestamp.

Do not use all of next week's data to claim what the model "knew" at the start of the week. This avoids overly optimistic evaluations from accidental lookahead bias.

Start with controlled trial tracking and logging forecasts rather than treating a historical preview as complete validation for every point in time.

### 13.3. Interventions Alter Outcomes

If a forecast warns a volume could hit threshold and the team resizes in time, not hitting the threshold later does not prove the alert was wrong.

Classify cases:

| Outcome | Interpretation |
| --- | --- |
| No action, threshold hit in horizon | Evidence of useful forecast |
| No action, threshold not hit | Review error margins, bounds, and external shifts |
| Action taken, threshold not hit | Cannot immediately label as false alarm |
| Action taken, still hit | Review lead time and action effectiveness |
| Data lost after alert | Insufficient evidence to score outcome |

Alert evaluation must tie to operational decisions, not just comparing a forecast point to an actual point.

### 13.4. Useful Criteria

- Was there enough time to act?
- Did recipients understand why the forecast alerted?
- Did alerts focus on actionable resources?
- Were there too many alerts from brief batches or valid resizes?
- What was the miss rate on important surges?
- Post-intervention, does the monitor reflect the new context reasonably?
- Are lost collection paths detected separately?

The count of forecast monitors created does not prove incident-prevention capability.

## 14. Limitations to Reflect in Design

### 14.1. Cannot Foresee Every External Change

Forecasts cannot automatically know tomorrow brings a huge new customer, a fresh campaign, or a bug multiplying logs severalfold. Changes absent from history require planning or additional signals.

### 14.2. Physical Relationships Can Be Non-Linear

CPU, latency, and throughput can behave non-linearly near saturation. Extrapolating a straight line on latency may not predict when a system destabilizes.

For such signals, understand model limits and keep current-impact monitors active. Do not use forecasts as proof of maximum system capacity.

### 14.3. Cleanup and Hard Limits Alter Data Shapes

A periodically purged volume forms a sawtooth curve. A quantity bounded in 0–100 has physical limits. Forecast models must be read within those mechanics.

If an extrapolated band produces values outside physical bounds, evaluate the risk of hitting the limit and model fit. Do not report impossible values as certain outcomes.

### 14.4. Forecasts Do Not Choose Remediations

An alert does not grant permission to delete data, change retention, or add resources. Runbooks and operational processes define options, ownership, and post-change verification.

Keep notifications specific enough to begin investigation without turning a projection into a contextless command.

## 15. Common Mistakes

| Misconception | Consequence | Check |
| --- | --- | --- |
| Current value is low so forecast alert is wrong | Ignores risk within horizon | Inspect future band edges |
| Looking only at reference line | Misses why bounds hit threshold | Check upper/lower bound |
| Raising deviations always lowers alerts | Misunderstands edge-based condition | Check preview after every change |
| `next_3d` means runs every three days | Misreads evaluation schedule | Separate horizon from frequency |
| Longer history is always better | Blends non-representative periods | Review mechanism shifts and model |
| Averaging across all volumes | Hides individual at-risk resources | Group by actionable unit |
| `used_pct` on 0–1 given threshold 85 | Mismatched threshold scale | Confirm unit and value domain |
| `free_bytes` using `max` and `>=` | Checks wrong risk direction | Use `min` and `<=` as appropriate |
| Filling missing data with zero | Produces wrong forecasts or fake states | Define zero meaning |
| Forecasting cumulative counter since boot | Projects a meaningless threshold | Pick the right operational metric |
| Skipping forecast review after resize | Retains stale history and assumptions | Re-check capacity, query, and model |
| Threshold uncrossed post-action = false alarm | Misjudges preventive value | Record impact of intervention |
| Forecast replaces all current thresholds | Misses rapid step jumps | Retain needed protective signals |

## 16. Lab Exercises

### Part A: Choose Question and Horizon

Pick a resource with an upward or downward trend in a learning environment.

Record:

```text
Quantity and unit:
Resource group:
Threshold of concern:
Verification time:
Preparation time:
Execution time:
Validation and buffer time:
Proposed horizon:
Action on alert:
```

Explain why the horizon provides enough time to act while remaining within the signal's useful projection range.

### Part B: Hand-Calculate Time to Threshold

A volume is at 62% used, rising steadily at 4 percentage points per day. Actionable threshold is 86%.

1. Calculate central time to threshold.
2. With a three-day horizon, does the central line touch it?
3. If the upper band edge hits 88% on day three, can an upward forecast alert trigger?
4. Explain why this is not a contradiction.

The central result is (86 - 62)/4 = 6 days. A three-day horizon does not cover the central line's crossing, yet the upper bound can satisfy the forecast condition.

### Part C: Verify Query Direction

For two metrics:

```text
used_pct: rising toward limit
free_bytes: falling toward reserve
```

Choose the outer aggregator and operator for each case. Write clear thresholds and units. You do not need to create real monitors to complete this design section.

### Part D: Compare Models or Algorithms

In learning data:

1. Keep the source query fixed.
2. Compare linear `default` with another model.
3. Include a step-change period and a normal period.
4. Note whether band edges cross the threshold, and in which interval.
5. If clear seasonality exists, try `seasonal` with qualifying history.
6. Record which model suits the question better and the supporting evidence.

Do not choose by fewest alerts. Consider risk-detection capability with lead time to act.

### Part E: Hand Over a Forecast Alert

Write a notification using the template:

```text
Resource and scope:
Metric and unit:
Current value:
Forecast threshold:
Horizon:
Direction and relevant band edge:
Timestamp forecast recorded:
Evidence to inspect:
First action:
Owner and runbook:
```

If test-sending in a sandbox, use authorized targets only. Testing delivery does not substitute for verifying the forecast and data model.

### Part F: Evaluate After a Hypothetical Action

Suppose an alert leads to cleaning up 100 GiB. Record:

- Status and forecast prior to action.
- Actual capacity change.
- Subsequent growth rate.
- New forecast at evaluation time.
- Remaining risk.
- Why the alert cannot be scored wrong just because the threshold is no longer hit.

## 17. Self-Check Questions

1. What does a forecast monitor add compared to a threshold on current values?
2. Why can a band edge cross threshold when the reference line has not?
3. How does increasing `deviations` affect band-edge evaluation?
4. How do `history`, forecast horizon, and evaluation frequency differ?
5. What trade-offs exist among linear `default`, `simple`, and `reactive`?
6. How many cycles does `seasonal` forecasting require at minimum per documentation?
7. Why must metrics be reviewed after a resize?
8. For `free_bytes`, why are `min(next_*)` and `<=` typically used?
9. Why should missing data not be zero-filled by default?
10. What can averaging across multiple volumes hide?
11. Why must timestamps and configurations be saved when evaluating forecast quality?
12. Does failing to cross threshold after intervention prove an alert was wrong?

A forecast monitor is useful when data is predictable, thresholds are meaningful, horizons give enough time to act, and recipients understand what the band says. Such configurations support early risk preparation, while root-cause verification and remediation choices still rely on system data and operational procedures.
