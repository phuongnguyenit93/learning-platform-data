# Timeshift, Smoothing, Anomaly, and Forecast in Analysis

A noisy metric line makes it hard to spot trends. A service with regular peak hours causes fixed thresholds to alert too often. A disk whose used capacity grows daily prompts the operations team to ask how long until it hits an actionable level. These questions require different analytical tools.

In Datadog, **timeshift** compares against a past interval, **smoothing** reveals trends by dampening fluctuations, **anomaly** detects behavior differing from a model's expectation, and **forecast** estimates future progression under assumptions from existing data.

This lesson explains when to use each tool, how to read illustrative queries, and which conditions to verify. Functions and parameters must match the metric type, version, and query context in use. Do not treat a model line as proof of root cause or a guarantee about the future.

## 1. Learning Objectives

After this lesson, you will be able to:

- Choose timeshift, smoothing, anomaly, or forecast based on the analytical question.
- Distinguish historical comparison from future forecasting.
- Explain the impact of smoothing on peaks, latency, and alerting.
- Read anomaly or forecast bands without assigning arbitrary certainty levels.
- Identify the effects of seasonality, baseline shifts, missing data, and tags.
- Validate a model using a historical interval not used for selection or training.
- Combine analytical outputs with operational data and service objectives.

You should understand metric types, rollups, source sets, and units. Metrics in examples use lab names and do not require enabling monitors or altering production systems.

## 2. Four Tools Answering Four Questions

| Tool | Primary question | What the output helps do | What it does not prove on its own |
| --- | --- | --- | --- |
| Timeshift | What did the same relative time in the past look like? | Compare shape and activity level | That the two periods share the same conditions or causes |
| Smoothing | What is the denoised trend of the series? | See baseline and longer-term variation | That short spikes no longer matter |
| Anomaly | Does current behavior differ from model expectations? | Narrow down timestamps and groups to inspect | That the system is failing or root cause is found |
| Forecast | If model assumptions still hold, what might future values look like? | Plan capacity and assess risk | That the future will unfold exactly along the forecast line |

They can be combined, yet each transformation layer must have a purpose. A query with too many functions becomes hard to explain when results diverge from expectations.

## 3. Prepare the Data Contract Before Adding Functions

Check the following information:

```text
What quantity does the metric measure and in what unit?
What does one point or observation represent?
What are the source set, environment, and service?
What are the data cadence and current rollup?
Are there missing points, late data, or tag changes?
Were there historical changes in definition or collection?
```

If half the sources send ms and the other half send seconds, no anomaly function can fix the semantics. If a high-load instance group drops out, the metric line may drop even though the system did not genuinely improve.

Models learn from the provided data. Data quality and scope stability are input prerequisites, not properties guaranteed by the model itself.

## 4. Timeshift: Bringing the Past onto the Same Comparison Axis

Example viewing current gauge:

```text
avg:lab.queue_depth{env:lab,service:checkout-worker}
```

Example shifting last week's data for comparison:

```text
timeshift(avg:lab.queue_depth{env:lab,service:checkout-worker}, -604800)
```

604,800 seconds is seven days by fixed second length. The illustrative function fetches data from a past interval and shifts it to compare on the current axis; it does not turn last week's data into a validated forecast.

### When Timeshift Is Useful

- Compare traffic with the same interval last week.
- Contrast usage trends before and after a change.
- Check whether a fluctuation repeats on a schedule.
- Spot differences between an anomalous period and a baseline period.

### Comparison Requires Equivalent Conditions

Last week may have differed in instance count, sales campaigns, holidays, request types, or version. A higher line alone is not enough to conclude performance worsened.

For latency, check route mix and traffic. For capacity, check whether resources were scaled or data was purged in between.

## 5. Time Alignment and Missing Data in Timeshift

Shifting an exact number of seconds does not always align with the same local business hour. Timezones and seasonal clock changes where applicable can offset calendar comparisons.

If the tool supports calendar or timezone alignment, check the option matching your question. Document whether you are comparing by a fixed second offset or by a calendar milestone.

### Tag Filters Also Apply to Historical Data

If filtering to a newly deployed version, last week may not have that same version. An empty timeshift may mean no matching series existed, not a historical value of 0.

Service, route, or tag renames in history can also make the two lines represent two different source sets.

### Computing Differences Needs Denominator Handling

A conceptual percentage comparison:

```text
100 × (current - past) / past
```

When the past value is 0 or missing, the result cannot be interpreted as a normal rate of change. With a very small baseline, percentages can look huge even for tiny absolute differences.

Inspect absolute difference, unit, and context together. Do not fill missing historical data with zero just to make the formula return a number.

## 6. Smoothing: Clarifying Trends by Reducing Fluctuation

A moving average is an intuitive example. Each point aggregates data from a recent interval.

Example function on a gauge:

```text
moving_rollup(avg:lab.queue_depth{env:lab,service:checkout-worker}, 300, 'avg')
```

The intent is viewing a rolling average over a 300-second interval with semantics supported by the function. Check input rollup and available resolution to know which points the calculation actually uses.

### Benefits

- Helps reveal trends when the series has short fluctuations.
- Supports comparing baseline levels over time.
- Reduces visual noise from certain erratic points for analytical goals.

### Trade-offs

- Short spikes can become lower or harder to see.
- Sudden changes can appear gradual.
- One anomalous point can affect many points in the sliding window.
- Results depend on smoothing length and method.

Keep an unsmoothed source or appropriately detailed resolution view beside the smoothed line during incident investigation. Do not look only at the filtered line and conclude no spike occurred.

## 7. Smoothing Differs from Rollup and Changing Collection Cadence

Fixed-bucket rollup, sliding windows, and source cadence are separate layers.

```text
Source cadence:
When data is measured or emitted.

Rollup:
How points are grouped by interval in the query.

Smoothing:
A transformation to view trends from existing data.
```

Increasing the smoothing window does not generate more data. It also does not fix missing or late-arriving sources.

### Preserve the Right Metric Type

A rolling avg of a gauge can be meaningful for baseline levels. Sums over overlapping count windows must be read carefully; summing those results further can count the same event multiple times.

A gauge holding local P95s after smoothing remains a transformation of those P95s. It does not automatically become the P95 of all requests in the longer window.

### Analytical Use and Alerting Use Need Separate Evaluation

A smooth, readable line does not prove it is suitable as the sole signal for alerting. Lag or masked peaks may fail response objectives.

Choose based on the impact to detect and test with representative data scenarios.

## 8. Anomaly: Differing from Model Expectations

Anomaly detection builds an expected level or behavior band from data according to an algorithm and configuration. Points outside the band are signals to inspect, not automatically incidents.

Example query shape:

```text
anomalies(avg:lab.queue_depth{env:lab,service:checkout-worker}, 'basic', 2)
```

This is an example to understand function structure. Algorithm, band width, and additional options must be chosen from real data behavior.

Datadog provides algorithms such as `basic`, `agile`, and `robust` in supported contexts. They differ in how they determine baseline, seasonality, or adaptation speed; they are not three rankable accuracy tiers for every metric.

### Choosing by Series Characteristics

| Characteristic to consider | Selection question |
| --- | --- |
| No clear seasonality | Is a non-seasonal baseline appropriate? |
| Daily or weekly rhythm | Do the algorithm and config describe the needed period? |
| Rapidly shifting baseline | How fast should it adapt, and is there a risk of treating a prolonged incident as normal? |
| Many noisy points or brief changes | How stable must it be, and is there a risk of reacting too slowly? |

In models supporting seasonality, sufficient history and repeated cycles are needed per specific requirements. Do not apply a single minimum number of days across all algorithms or seasonality options.

## 9. Anomalous Does Not Mean Bad; Normal Does Not Mean Safe

Traffic surging outside the baseline might come from a successful campaign. A sharp queue drop might come from better worker throughput or stopped input. A steady high error rate can become typical behavior yet still fail service objectives.

Separate three questions:

```text
Does it differ from expected behavior?

Does it cause unacceptable impact?

What is the cause?
```

Anomaly mainly supports the first question. Experience signals, operational thresholds, and investigation are needed to answer the other two.

### Band Width Is Not a Simple Probability Guarantee

Parameters controlling the band affect sensitivity. Do not interpret a value as "guaranteed to cover 95% of future scenarios" without grounding in the model and assumptions.

Wide bands alert less often yet can miss changes. Narrow bands are sensitive yet noisier. Evaluate against data and required actions.

### Grouping Can Change the Problem

A service-wide total series can be smoother than low-request individual groups. Grouping by a high-cardinality dimension creates many series with short histories or sparse data.

Do not assume the same anomaly configuration suits every group. Check sample count, freshness, and stability of each scope.

## 10. Forecast: Conditional Projection from History

Forecast estimates future values according to a model and observed data.

Example query shape:

```text
forecast(avg:lab.disk_used_percent{env:lab}, 'linear', 2)
```

This illustrates function structure for a trending gauge. History, model, period, or forecast band options should follow supported capabilities and be validated for the need.

### When Forecast Is Useful

- Estimate remaining time to a capacity threshold.
- Plan scaling or remediation ahead of a rising trend.
- Compare scenarios under explicit assumptions.
- Determine when a capacity plan needs re-evaluation.

### Forecast Differs from Timeshift

Timeshift overlays an interval that already happened for comparison. Forecast creates an estimate for an interval that has not happened based on a model. Both lines can appear together, yet they carry different levels of evidence.

Do not call similarity between today and last week a verified forecast for next week.

## 11. Threshold Forecasting Requires Preserving Units and Assumptions

Example of a simple hand calculation:

```text
Current capacity used: 40%.
Assumed actionable level: 80%.
Trend: increasing by 1.5 percentage points per day.

Time to threshold ≈ (80 - 40) / 1.5 ≈ 26.7 days.
```

This is a linear scenario, not a certain conclusion. "1.5 percentage points" differs from a 1.5% relative compounding increase.

Factors that can invalidate assumptions:

- Data cleanup or retention policy changes.
- Capacity additions or workload migrations.
- Changes in traffic and payload sizes.
- Throttling mechanisms making behavior non-linear near saturation.
- Changes in metric definition or source set.

A model without physical constraints can output values outside meaningful bounds, such as percentages over 100. That must be interpreted through model limits and system behavior, not hidden by clipping the graph axis.

### Forecast Bands Reflect Model Uncertainty

A center line should not be read in isolation from its band and assumptions. Distant horizons usually carry greater uncertainty, and changes absent from history cannot be anticipated by the model.

When planning, document operational scenarios affecting outcomes and when to refresh the forecast. Do not automatically change production configs merely because a forecast line crosses a threshold.

## 12. Missing Data, Late Data, and Baseline Shifts Affect All Four Tools

| Input issue | Possible consequence |
| --- | --- |
| Filling zero into a gauge that lost samples | Creates a false drop for smoothing, anomaly, or forecast |
| Late-arriving data | Historical results can change upon re-querying |
| Stale source snapshot re-read | Series looks fresh yet does not reflect real updates |
| Service or tag rename | Cuts history or swaps source set |
| Adding more instances | Total rises even while per-instance load stays constant |
| Metric type or unit change | Before and after history no longer share a contract |
| Request mix shift | Latency changes because of work composition |

Before tuning a model to "fit the curve", check the source and query. A baseline skewed by missing data should not be fixed by heavier smoothing.

### Operational Thresholds Still Play a Role

For clear limits like near-full disk or unacceptable errors, a well-founded threshold protects the service even when a model considers the behavior familiar.

Anomaly and forecast add context; they do not automatically replace every known condition.

## 13. Validating with History Unused for Selection

A forecast check can simulate a past point in time:

```text
Pick timestamp T.
Use only data prior to T as permitted by the model.
Forecast an interval after T.
Compare against data that actually occurred in that interval.
```

Do not let future data leak into training, parameter tuning, or evaluation while still calling it realistic forecast performance.

### Evaluating Forecast

Inspect errors in original units, systematic bias, threshold-crossing timing, and decision usefulness. A small average error can still miss a critical period.

Percentage metrics must handle zero or near-zero values. Do not pick an error metric just because it outputs a flattering number.

### Evaluating Anomaly

Use known events and representative normal periods:

- Did it detect important incidents?
- Were there many unactionable notifications?
- Was detection early or late relative to impact?
- Is it detecting tag changes or lost sources instead of application issues?

Count episodes or appropriate operational actions, rather than counting every out-of-band point as an independent incident.

### Testing Multiple Contexts

Include weekdays, peak days, release periods, and low-load hours if relevant. Do not cherry-pick a single favorable historical segment and assume the config fits long term.

## 14. Synthesis Scenario: Queue Rising During Peak Hours

A queue has a peak every afternoon. Today the queue rises higher than usual with a sustained backlog.

Views you can use:

1. **Timeshift:** compare with the same period last week; check if schedule and traffic are equivalent.
2. **Smoothing:** view sustained baseline rise while keeping the unsmoothed line to see peaks.
3. **Anomaly:** check whether behavior diverges from the expected band of a seasonality-aware model.
4. **Forecast:** only if the trend is sufficiently consistent, estimate risk of hitting threshold under stated scenarios.
5. **Operational data:** inspect enqueue rate, processing rate, job age, worker errors, resources, and deployment changes.

Even if all four analytical lines look "notable", you still do not know why the queue grew. Incoming load may have risen, workers may have lost capacity, or a dependency may be slow. Investigate using appropriate metrics, logs, and traces.

After taking action, confirm by impact: did backlog drop, did jobs complete, and did wait times return to suitable levels? An anomaly line returning inside the band does not automatically prove every consequence is resolved.

## 15. Turning Findings into Actionable Alerts

An analytical function on a dashboard differs from an alerting monitor. When moving to alerts, also verify conditions, window, anomaly direction, missing data, and response ownership according to the supported monitor type.

Notifications should explain:

- The metric and service scope.
- What differs from expectation or what risk is forecasted.
- What impact to check.
- Link to data and first investigation step.
- Key model assumptions if relevant.

Do not write alerts as if the model already found the root cause. "Queue exceeded expected band" is more concrete than an unproven claim that "database is broken".

Frequency and sensitivity should be evaluated by actionable value, not merely the ability to flag many unusual points.

## 16. Cardinality, Cost, and Query Complexity

Each group can generate a separate analytical series. Grouping by too many dimensions makes data sparse, shortens per-group history, and makes outputs hard to evaluate.

Pick actionable dimensions like service, region, or normalized workload group. Avoid request IDs or user IDs in custom metrics.

Adding smoothing, timeshift, or reducing displayed points does not automatically reduce collected combinations. Metric usage must be evaluated at the source and per product model, separate from graph complexity.

Keep queries explainable. If stacked transformations make on-call engineers unsure what a number represents, split into clearly named views and verify each piece.

## 17. Analysis Documentation Template

```text
Operational question:
Metric / type / unit:
Organization / site / environment:
Source set and tags:
Time range, timezone, and rollup:

Tool: timeshift / smoothing / anomaly / forecast
Parameters and rationale:
Seasonality or business schedule:
Historical range:
Data quality and missingness:
Known baseline changes:

Verification evidence:
What the result supports:
What the result does not prove:
Decision or next verification step:
When to re-evaluate:
```

Do not include secrets or unnecessary user data in notes. The goal is enabling others to reproduce and assess the applicability conditions of the conclusion.

## 18. Thought Practice Exercises

A capacity-used dashboard rose steadily for weeks. Last week there was a major data cleanup. Today one source group stopped sending samples, yet the query fills zero. An operator applies heavy smoothing, forecasts, and concludes no scaling is needed yet.

Answer:

1. Which changes stop history from being a simple steady trend?
2. What distortion can filling zero create?
3. What information does smoothing hide or delay?
4. What context about the cleanup does last week's timeshift require?
5. What assumptions must the forecast state before being used for planning?
6. What actual data and capacity must be checked independently of the model curve?
7. How would you validate the forecast using a historical timestamp to avoid using future data?

Your work is complete when you address input quality before tuning models, preserve units, and do not treat forecasts as hard guarantees.

## 19. Self-Check

1. How does timeshift differ from forecast in type of evidence?
2. Why is seven days in seconds not always the same local business hour?
3. What does smoothing help reveal and what can it mask?
4. Which question does anomaly answer before knowing impact or cause?
5. Under what circumstances can "normal" according to a baseline still be unsafe?
6. With what assumptions must model bands be interpreted?
7. How do changes in instance count, tags, or units affect history?
8. What data leakage must historical forecast validation avoid?
9. When used for alerting, what additional conditions are needed beyond a graph query?

Answer using analytical goal, data scope, and next decision. The four tools are useful when they sharpen questions and are read alongside operational evidence from the system.