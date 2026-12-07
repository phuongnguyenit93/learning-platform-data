# Anomaly Monitors and Historical Data Requirements

An API typically receives many requests during business hours and few at night. A traffic rate of 300 requests per second may be normal at 02:00 yet suspicious at 10:00. A fixed threshold can hardly express that distinction adequately.

Anomaly monitors in Datadog detect when a metric deviates from behavior expected based on history. They fit when data follows a clear enough pattern for past comparison to be meaningful. Before selecting an algorithm or sensitivity, confirm that history for the exact series and scope is sufficient, consistent, and representative of the current system.

This lesson guides selecting use cases, checking historical requirements, reading key parameters, and evaluating a configuration before putting it into operations. Metrics, expected bands, and scenarios in examples are illustrative, not results executed on your Datadog account.

After this lesson, you can:

- Explain anomalies in terms of a time-varying baseline.
- Distinguish expected band width from the ratio of anomalous points required to trigger a monitor.
- Check history by seasonality and by data group.
- Choose basic, agile, or robust according to signal characteristics.
- Distinguish baseline-building history, `query_window`, and `alert_window`.
- Recognize risks from sparse data, zeros, tag changes, or behavioral shifts.
- Design tests to evaluate an alert's operational value.

## 1. An Anomaly Is a Deviation from Expected Behavior

A conceptual model:

```text
Series history
+ seasonal patterns and algorithm
→ expected value band over time

Current observed value
+ direction to detect
→ is the point considered anomalous?

Ratio of anomalous points in the window
→ alert condition
```

Anomaly detection can account for trends, time of day, and day of week. It adds a way of asking questions when static thresholds struggle to cover those patterns. [Datadog Anomaly Monitor](https://docs.datadoghq.com/monitors/types/anomaly/)

### 1.1. A Value Can Be Normal or Anomalous Depending on Time

Traffic example for an internal lookup portal:

| Time | Illustrative expected band | Observation | Interpretation |
| --- | --- | --- | --- |
| Night | 120–220 requests/s | 180 | Within band |
| Business hours | 900–1,300 requests/s | 300 | Lower than expected |
| Weekend | 180–400 requests/s | 300 | May be normal for the weekly cycle |

These bands are set by the lesson for illustration. Real models do not simply average the same hour and add a constant.

The key question is: "Unusual compared to what behavior, and in what time context?"

### 1.2. Anomalous Does Not Automatically Mean an Incident

A campaign increasing traffic can produce a statistically valid anomaly without needing to page on-call staff. Conversely, a system can operate at a dangerous level long enough that the metric no longer differs much from recent history.

Therefore, distinguish:

- Anomalous according to the model.
- Operational or user impact.
- Action required.
- Limits that must never be crossed regardless of history.

An anomaly monitor does not choose the actionable impact level for you.

### 1.3. Anomalies Do Not Replace Known Hard Thresholds

If disk space is nearly full, an absolute limit usually still needs monitoring. Disk usage rising steadily just like previous weeks does not make remaining space safe.

Similarly, latency above a committed limit has its own significance, even if the model does not flag it as novel. You can use anomaly detection to spot unexpected shifts and thresholds to guard known boundaries, with each monitor serving a clear purpose.

## 2. Choose Signals That Can Be Learned from History

| Signal | Suitability to consider | What to verify |
| --- | --- | --- |
| Traffic with daily and weekly rhythms | Often a good candidate | Is the cycle stable and is data long enough? |
| Transactions growing gradually with scale | Can be suitable | How does the algorithm react to baseline shifts? |
| Irregularly fluctuating random gauge | Use caution | Does a baseline add value over a simple threshold? |
| Rare errors, many zero-event periods | Usually hard to use directly | Zeros, sparse data, and single-error impact |
| Newly collected metric | Not yet suited for long seasonal models | Is there enough history for the right cycle? |
| Signal appearing once a month | Needs another design or suitable history | Emission cadence and run-check requirements |
| Resource with a hard limit | Anomaly is only supplementary if useful | Keep appropriate absolute-limit monitors |

Datadog describes anomaly detection as a tool for metrics with predictable patterns rather than every data source. [Anomaly Monitors FAQ](https://docs.datadoghq.com/monitors/guide/anomaly-monitor/#should-i-use-anomaly-detection-for-everything)

A practical check is to open the history and ask yourself: "Can I explain most normal ups and downs by time, system activity, or business schedule?" If not, investigate the signal before trusting an automated expected band.

## 3. Historical Requirements: Sufficient Cycles Are the Starting Point

### 3.1. Seasonality Defines the Time Pattern to Learn

For seasonal algorithms, meaningful choices are:

| Seasonality | Pattern to look for |
| --- | --- |
| Hourly | Repeating pattern within each hour |
| Daily | Pattern by time of day |
| Weekly | Pattern by time of day and day of week |

Hourly does not mean only looking back one hour. Nor is weekly a seven-day rolling window for setting a threshold. It is the cycle type the model must learn.

An application busy only Monday through Friday may need weekly seasonality because Monday at 10:00 and Sunday at 10:00 behave differently.

### 3.2. Minimum History by Seasonality

Datadog documentation requires a minimum of three historical cycles for a baseline under the chosen seasonality:

| Seasonality | Minimum history required |
| --- | --- |
| Hourly | Three hours |
| Daily | Three days |
| Weekly | Three weeks |

Insufficient history can prevent the model from building a baseline or keep the monitor from evaluating usefully. [Troubleshooting No Data — Historical Data](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/#insufficient-historical-data-anomaly-and-forecast-monitors)

Seasonal algorithms can use longer history than the minimum; anomaly documentation mentions using up to six weeks. Minimum history is not certification that the model is ready for operations. [Anomaly Monitor — Seasonality](https://docs.datadoghq.com/monitors/types/anomaly/#seasonality)

This three-cycle rule applies in the context of seasonal algorithms. Basic does not learn seasonality and uses shorter history; do not apply "every anomaly must wait three weeks" to basic.

### 3.3. Three Calendar Weeks Do Not Equal Three Weeks of Quality Data

Suppose a metric started existing 25 days ago, yet:

- It only emitted for the first 10 days.
- Then a week was lost due to a misconfiguration.
- The service name changed three days ago.
- Group-by region only appeared yesterday.

You do not yet have sufficient evidence that the evaluated series has three representative weekly cycles. Check the actual data, not just the metric or monitor creation date.

### 3.4. Distinguish a New Metric from a New Monitor

A newly created monitor can query a metric that already has stable history. A long-standing monitor can switch to a new scope with almost no history.

Therefore, check the history of the exact query and series the monitor uses. Monitor creation date is not a proxy for data maturity.

## 4. History Must Match Scope and Meaning

### 4.1. Same Metric Name Does Not Guarantee Same Series

Suppose there is a COUNT metric `lab.portal.requests` with `env`, `service`, and `region` tags.

```text
sum:lab.portal.requests{env:prod,service:catalog-api} by {region}.as_rate()
```

Service-wide history does not guarantee every region has enough data. A region opened yesterday is a new group, even if the total metric has existed for months.

Grouping by `version` or `pod` creates many short-lived groups that struggle to accumulate long seasonal history. Choose stable groups aligned with operational questions, such as `region` or `service` when appropriate.

### 4.2. Changing a Query Can Change What Is Being Learned

Changes requiring re-evaluation:

| Change | Why re-check history? |
| --- | --- |
| Removing a region filter | Mixes in another load group |
| Adding group by endpoint | Creates smaller series with different histories |
| Switching sum to average | Changes the aggregated quantity |
| Switching count to rate | Changes interpretation and unit |
| Changing event definition | Before and after data no longer share the same meaning |
| Changing sampling or instrumentation | Can create an observation-induced baseline shift |

Do not claim every action "resets training" via the exact same mechanism. What you must do is inspect the new query's baseline and history rather than assuming model quality remains intact.

### 4.3. History Should Represent Current Operations

A system that recently migrated most users to another region may have weeks of data, yet load distribution just shifted significantly.

Similarly, history from an early pilot-only phase may not represent full production. A model does not inherently know that a step increase was an approved business decision.

Document major historical changes and observe how algorithms respond. That is model evaluation, not a reason to arbitrarily discard all pre-change data.

### 4.4. Incident History and Special Days

A holiday, sales event, or prolonged outage can generate unusual data. Check whether they appear in the period used to evaluate the configuration.

Do not assume a seasonal monitor automatically knows all holidays or campaign schedules. Weekly describes a weekly rhythm, not a complete organizational business calendar.

## 5. Basic, Agile, and Robust

The three current algorithms address different signal patterns and shifts.

| Algorithm | Key characteristics | Question when choosing |
| --- | --- | --- |
| Basic | Band based on recent quantiles, no seasonal learning | Does the signal need an hourly/daily/weekly model? |
| Agile | Learns seasonality and adapts faster to level shifts | Are baseline shifts usually approved behavior? |
| Robust | Learns seasonality, keeps baseline steadier against prolonged shifts | Should a prolonged baseline shift continue to be flagged as anomalous? |

Datadog explains that basic uses rolling quantiles, agile is based on a modified SARIMA, and robust is based on seasonal-trend decomposition. [Introducing Datadog's Anomaly Detection Algorithms](https://www.datadoghq.com/blog/introducing-anomaly-detection-datadog/)

### 5.1. Basic Does Not Solve Missing Seasonality by Guessing Cycles

Basic can display bands sooner than a model requiring multiple cycles. That does not make it an equivalent substitute for weekly when data is insufficient.

If daytime traffic is high and nighttime traffic is low, a model unaware of daily cycles can interpret normal transitions differently than intended. Choose basic because the signal characteristics fit, not just to see bands right away.

### 5.2. Agile and Baseline Shifts

For example, a release increases valid requests by launching a new feature. If the new level is expected, adapting quickly can help.

However, if an outage causes a prolonged traffic drop, adaptability brings a trade-off: bad behavior lasting long enough can affect expectations. Inspect that scenario in preview and keep independent impact signals.

### 5.3. Robust and Prolonged Changes

If a team needs to keep flagging a prolonged drop compared to old behavior, a steadier baseline may fit better. In exchange, an intentional change may remain flagged while the model adapts.

No algorithm inherently knows whether a deployment-induced shift is good or bad. Base the choice on real service examples.

### 5.4. Compare on the Same Data

Keep metric query, scope, seasonality, and historical range fixed when comparing algorithms. Changing those simultaneously makes it hard to tell what caused differences.

Do not pick an algorithm simply because its band hugs the data line most tightly. Too tight a band can cause non-actionable alerts; too wide a band can miss important shifts.

## 6. Three Different Sensitivity Controls

### 6.1. Band Width: Deviations or Bounds

The `anomalies()` function draws an expected band on graphs. Bounds control band width; increasing this value generally keeps more points inside the band. [Algorithms — Anomalies](https://docs.datadoghq.com/dashboards/functions/algorithms/#anomalies)

Bounds are not an error request percentage or percentage drop. Nor should a bounds value be extrapolated into an exact probability such as "every point outside the band is definitely an incident with 99.7% confidence." Operational data and algorithms are not guaranteed to satisfy that assumption.

### 6.2. Detection Direction

Choose direction by impact:

| Direction | Example purpose |
| --- | --- |
| Below | Detect an unusual drop in requests |
| Above | Detect an unusual spike in retries |
| Both | Care about both increases and decreases from expected |

If you only want to catch traffic drops, the `below` direction can reduce dealing with valid spikes. However, traffic spikes can still cause overload, so that may be a separate question needing its own signal.

### 6.3. Ratio of Anomalous Points in the Trigger Window

A monitor does not just ask whether one point fell outside the band. It can require a fraction of points in the alert window to be deemed anomalous.

Hypothetical example with 30 full one-minute buckets:

```text
Trigger window: 30 minutes
Critical threshold: 0.8
At least 80% of evaluated points must be anomalous.

24 / 30 = 0.8
```

This example assumes every bucket has a valid point, no missing data, and uses `>=` as in the illustrative query. Do not assume every case is simply counting 24 wall-clock minutes, because rollups, missing data, and query structure can change the set of evaluated points.

### 6.4. Do Not Mix Up Three Types of Percentages

A phrase like "alert on 80% anomaly" easily causes confusion among:

- Traffic dropping by 80%.
- 80% of requests failing.
- 80% of points in the window falling outside the band.

An anomaly threshold like `0.8` refers to the third kind. How large or small the deviation from the band is differs from the proportion of points outside the band.

## 7. Baseline History, `query_window`, and `alert_window`

This is an easy area to misread in anomaly queries.

| Component | Role |
| --- | --- |
| Baseline history | Provides data for the model to determine seasonal expectations |
| `query_window` | Context range shown on notification graphs |
| `alert_window` or `trigger_window` | Point range used to evaluate the anomaly condition |
| `recovery_window` | Range used to evaluate the recovery condition |
| `interval` | Rollup bucket length of the anomaly query |

According to Datadog documentation, `query_window` does not replace `alert_window` during evaluation and must be at least as long as `alert_window`. [Anomaly Monitor — Query](https://docs.datadoghq.com/monitors/types/anomaly/#query)

For example, a configuration has:

```text
Seasonality: weekly
Available history: multiple weeks
query_window: last_4h
alert_window: last_30m
```

Do not read this as "the model only learns four hours of history" or "the monitor requires four hours of anomalies." The `last_4h` part serves display context in that anomaly query structure.

### 7.1. Trigger Window and Recovery Window Must Be Consistent

A recovery window that is too short can create conflicting conditions: the longer preceding period still has enough anomalous ratio to alert, while the last few minutes are normal enough to recover.

Datadog enforces constraints between the two windows and thresholds to prevent alert and recovery conditions from being met simultaneously. Starting with equal window lengths is usually easier to explain; adjust later based on needs and constraints accepted by the editor.

### 7.2. Rollup Interval Affects Resolution

Buckets that are too large can hide brief shifts. Buckets that are too small can expose noise the monitor does not need to react to.

For anomalies, check the rollup both in advanced options and in the metric query. If the query already specifies an explicit rollup, it can affect how other rollup selections apply. [Anomaly FAQ — Rollup](https://docs.datadoghq.com/monitors/guide/anomaly-monitor/#how-does-setting-the-rollup-interval-in-advanced-options-differ-from-setting-it-on-the-query-using-rollup)

Do not change rollup merely to make bands look smoother. Check consequences for detection time and brief incidents of concern.

## 8. Sparse Data, Zeros, and Baselines

### 8.1. Zeros Must Have Meaning

For request counts emitted regularly or represented completely, an interval truly having zero requests can meaningfully be zero. Yet a disconnected collector also makes data disappear.

If the model treats every missing interval as zero, collection loss can trigger a traffic-drop anomaly. If it ignores every missing interval, you might miss an important observability gap. Define the data contract and desired reaction.

### 8.2. `count_default_zero` Is Not a Button to Make Models More Accurate

The `count_default_zero` parameter controls how missing count values are interpreted. Datadog's FAQ notes periodic jobs that only emit counts while running: they may need different handling than treating gaps between runs as zero. [Anomaly FAQ — Count Metrics](https://docs.datadoghq.com/monitors/guide/anomaly-monitor/#what-if-i-want-my-count-metric-treated-as-a-gauge)

Choose based on source definition, not a desire to make alerts go away. For a signal appearing once per hour, ask whether anomaly detection fits better than a scheduled monitor or completion check.

### 8.3. Verify Emission Cadence with Real Data

A continuous line chart can hide gaps due to rendering or fill behavior. Inspect timestamps and try views that show individual data points clearly to determine actual emission cadence.

Datadog provides guidance on inspecting sparse data and adjusting full window, delay, or schedules based on source traits. [Monitoring Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitoring-sparse-metrics/)

Adding fill does not create observed operational history. It adds an assumption about values during missing intervals, and that assumption can influence the baseline.

### 8.4. Missing History Is Not Stability

A new region lacking bounds or a monitor not yet evaluating usefully does not mean the region is healthy. You need meaningful interim monitoring—such as thresholds on known impact signals—until seasonal modeling requirements are met.

Do not switch weekly to daily just to clear historical requirements if the system clearly differs between weekdays and weekends.

## 9. Time Zones and Business Schedules

If behavior follows local time, configure the model for that context. With agile or robust and daily/weekly seasonality, Datadog supports time zones to handle local rhythms and daylight saving time changes. [Anomaly Detection and Time Zones](https://docs.datadoghq.com/monitors/guide/how-to-update-anomaly-monitor-timezone/)

For example, an employee-only service used during business hours in one region should be evaluated against that local rhythm. For a global service, a single time zone may not explain every user cohort; scoping by operational region may be needed if data and ownership align.

Time zones do not solve every special schedule:

- Holidays do not occur every week.
- Campaigns may run only once.
- Business-hour policy shifts can establish a new baseline.
- A monthly scheduled job is not fully described by weekly seasonality.

Document known exceptions and review monitor behavior around them. If using downtimes for planned activities, still verify data and status after that period.

## 10. A Readable Illustrative Configuration

Suppose the system has a COUNT metric `lab.portal.requests` with confirmed counting semantics, unit, and emission cadence. The goal is to detect traffic drops outside the weekly pattern of a stable API.

Illustrative design:

| Component | Choice |
| --- | --- |
| Scope | Prod, `catalog-api`, one stable region |
| Displayed metric | Request rate |
| Algorithm | Robust |
| Seasonality | Weekly |
| Direction | Below |
| Deviations | 3 |
| Trigger window | 30 minutes |
| Recovery window | 30 minutes |
| Critical threshold | 0.8 |
| Critical recovery | 0 |
| Interval | 60 seconds |
| Query window | Four hours of context |
| Historical data | Verified sufficient cycles and quality |

These values are not defaults to apply to every service.

### 10.1. Illustrative Query

```text
avg(last_4h):anomalies(
  sum:lab.portal.requests{env:prod,service:catalog-api,region:ap-southeast-1}.as_rate(),
  'robust',
  3,
  direction='below',
  alert_window='last_30m',
  interval=60,
  count_default_zero='true',
  seasonality='weekly'
) >= 0.8
```

The query is wrapped onto multiple lines for readability; when entering it, use syntax accepted by the editor. This is an example explaining components, not an executed command.

In this example, `true` is only appropriate if count representation and missing data have been verified against the source contract. It does not replace an independent monitor checking the ingestion pipeline.

### 10.2. Relevant Options Section

The snippet below is only the relevant configuration section, not a complete monitor creation request body:

```json
{
  "thresholds": {
    "critical": 0.8,
    "critical_recovery": 0
  },
  "threshold_windows": {
    "trigger_window": "last_30m",
    "recovery_window": "last_30m"
  }
}
```

`critical` in options must match the query threshold; `trigger_window` must match `alert_window`. Recovery thresholds are expressed as the ratio of anomalous points in the recovery window. With `critical_recovery` at 0, the aim is zero remaining anomalous points in the recovery window.

When managing via API, start from a configuration created and checked in the UI and export JSON per Datadog guidance, rather than guessing the entire payload. Also verify feature and API availability in your current account plan.

### 10.3. What This Configuration Does Not Automatically Confirm

It does not prove:

- The traffic drop is an incident rather than valid lower demand.
- Arriving requests are processed properly.
- A new region also has sufficient history.
- The metric pipeline is healthy when data is absent.
- The 80% threshold is the right reaction level for the team.

Those require supplementary signals and verification procedures.

## 11. Setup and Verification Workflow in Datadog

### Step 1: Confirm the Operational Question

For example: "Detect traffic drops unexplained by daily and weekly rhythms, to inspect the API ingress path."

Record what recipients will do when notified. If there is no action, an analytical view may suffice instead of a paging monitor.

### Step 2: Check the Source Query

Open the metric in Explorer or a dashboard with the right scope. Confirm:

- Unit and metric type.
- Aggregation across series.
- Tags and groups.
- Emission cadence.
- Data-loss periods.
- Instrumentation changes.

Do not start from deviations before the query reflects the right quantity.

### Step 3: Inspect History by Cycle

View multiple complete cycles and intended groups. Note when data started and where major shifts occurred.

For weekly, check both weekdays and weekends. For daily, check peak and off-peak hours. Do not cherry-pick the cleanest-looking graph segment.

### Step 4: Choose Algorithm and Seasonality

Start from signal traits, then compare on the same history. A series with frequent valid baseline shifts needs different evaluation than one with a stable baseline.

If history is insufficient, note what is missing and maintain suitable interim monitoring while waiting.

### Step 5: Design Direction, Width, and Windows

Change one element deliberately:

1. Direction of interest.
2. Deviations.
3. Trigger window.
4. Ratio of points required to be anomalous.
5. Recovery window and threshold.
6. Interval and data policy.

Do not change everything at once and judge simply by whether the band looks nicer.

### Step 6: Inspect History and Preview

Use Historical View to understand patterns, and Evaluation Preview to see how the current configuration interprets fluctuations. Pick examples including:

- Known incidents.
- Normal volatile periods.
- Intentional baseline shifts.
- Special days.
- Missing-data periods.

Preview provides evidence of expected configuration behavior on available data. It does not prove all that data was ready on time in the past.

### Step 7: Deploy to an Accountable Observation Scope

Before expanding routing, ensure notifications contain scope, window, deviation direction, and investigation path. Track responder feedback to see whether alerts aid decisions or just add toil.

Creating live monitors and sending notifications must use permissions, environments, and destinations authorized by the organization.

## 12. Scenario: Business-Hours Traffic Drop

### 12.1. Initial Data

Catalog API has five weeks of history in one region. The team confirmed:

- Each weekday has a morning ramp-up.
- Weekends are noticeably lower.
- Metrics and tags stayed stable.
- One data gap has been identified.
- This region was not newly opened.
- Independent request metrics and ingress checks exist.

The team chooses weekly seasonality to distinguish weekdays from weekends. Having five weeks does not automatically prove a good configuration; it merely satisfies the prerequisite to continue testing.

### 12.2. A Drop Requiring Investigation

During hours that normally see 1,000–1,300 requests/s, observations drop to 350 requests/s. A static low threshold of 200 has not fired, because 350 is still above 200.

If the anomaly band at that time has a lower bound around 800 per the example, the 350 points can be flagged `below`. When the ratio of points in the trigger window meets the condition, the monitor alerts.

Here, anomaly detection identifies a time-contextual difference. It has not determined whether requests were lost at DNS, gateway, client, or user demand.

### 12.3. Check Independent Signals

On-call staff cross-check:

| Signal | Question |
| --- | --- |
| Synthetics or ingress checks | Can users reach the API? |
| Gateway metrics | Are requests being blocked or rerouted? |
| APM | Are incoming requests failing or slow? |
| Logs | Are there auth, routing, or config errors? |
| Deployments and changes | Was there a change near the start time? |
| Metric source | Did the drop result from instrumentation or collector issues? |

If Synthetics and gateway traffic both show issues, the ingress-impact hypothesis grows stronger. If only one app metric drops right after an instrumentation change, prioritize checking the observability pipeline.

### 12.4. Valid Change Scenario

Next week, the organization migrates users to a new API as planned. A prolonged traffic decline on the old API is expected and approved.

A robust model may continue flagging the drop as unusual relative to old history. Do not solve this by raising deviations so high that real incidents are masked. Review the monitor's purpose, scope, and service lifecycle.

A monitor that was right for the old system may no longer need the same definition after an architectural change.

## 13. Evaluating Alert Quality

### 13.1. Build a Dataset with Operational Labels

Do not just label "true anomaly" by chart shape. For each case, record:

- Was there actionable impact?
- Did the alert detect it?
- When was it detected relative to when action was needed?
- Were normal periods alerted?
- Was recovery appropriate?
- Was there enough data to conclude?

These labels reflect monitor purpose rather than trying to guess every statistical anomaly.

### 13.2. Compare Configurations with Concrete Results

| Trial config | Known incidents | Non-actionable alerts | Detection time | Notes |
| --- | --- | --- | --- | --- |
| A | Record detected/missed | Record | Record | Band, window, seasonality |
| B | Record detected/missed | Record | Record | Keep same comparison data |

This is a template to fill from testing, not Datadog measurements.

Zero alerts during a normal week does not prove sensitivity. Catching one incident does not prove low noise across all other periods.

### 13.3. Review After Major Changes

Re-evaluate when:

- Adding a region or major customer.
- Changing sampling, metric type, or tag names.
- Changing periodic behavior.
- Shifting traffic between services.
- Changing job schedules.
- Experiencing a prolonged bad period that shifts baseline behavior.

The goal is to confirm the model still answers the current question, not to keep tweaking until alerts never happen.

## 14. Common Pitfalls

| Issue | Possible cause | Approach |
| --- | --- | --- |
| No useful baseline shown | Missing cycles or new series | Check history of exact query and groups |
| Weekly behaves unexpectedly on new metric | Fewer than three suitable weeks | Wait for sufficient data; use suitable protective signals |
| Daily alerts on weekends | Weekly rhythm unrepresented | Check seasonality and sufficient history |
| Many anomalies on sparse source | Unsuitable zeros, fill, or cadence | Define data contract |
| Band changes when zooming | Different rollup and resolution | Compare same query, interval, and monitor context |
| Prolonged alerts after valid change | Baseline reflects old level | Review purpose and algorithm reaction |
| Agile adapts to prolonged bad state | Level shift affects predictions | Evaluate robust and independent impact signals |
| New group lacks protection of old ones | Insufficient group history | Review group-by lifecycle |
| Thinking 0.8 means 80% drop | Confusing anomalous point ratio with drop size | Document exact threshold quantity |
| Thinking `last_4h` is trigger window | Confusing `query_window` with `alert_window` | Read anomaly query structure |
| Raising bounds to silence all alerts | Masking useful signals too | Re-evaluate false alarms and misses |
| Treating anomaly as root cause | Model only detects behavioral deviation | Investigate logs, traces, and dependencies |

An anomaly can look different when zooming in because points aggregate at a different resolution. Datadog's FAQ explains this; use the monitor's configuration and window as the anchor when comparing. [Anomaly FAQ — Zoom Levels](https://docs.datadoghq.com/monitors/guide/anomaly-monitor/#why-does-an-anomaly-disappear-when-i-zoom-in)

## 15. Lab Exercises

### Part A: Check Data Readiness

Select a metric with a clear time rhythm in a learning environment. Build a table:

| Item | Result to record |
| --- | --- |
| Metric and unit | Fill in |
| Query and scope | Fill in |
| Group by | Fill in |
| History per group | Fill in |
| Expected seasonality | Fill in |
| Missing-data gaps | Fill in |
| Major historical changes | Fill in |
| What does zero mean? | Fill in |
| Actionable impact | Fill in |

Conclude whether data is sufficient to try seasonal anomaly detection or what prerequisites are still needed. Do not conclude based solely on metric creation date.

### Part B: Calculate Anomalous Point Ratio

Suppose the window has 20 valid points at the same resolution:

- 15 points below the band.
- 5 points inside the band.
- Direction is `below`.
- Critical threshold is `0.8` with operator `>=`.

The ratio is 15/20 = 0.75, so it has not reached 0.8. With 16 points below, the ratio is 0.8 and meets the illustrative condition.

Explain why this result does not state by what percentage traffic dropped.

### Part C: Distinguish Three Ranges

A configuration has weekly seasonality, `query_window` `last_4h`, and `alert_window` `last_30m`.

1. How many historical cycles are required at minimum for the seasonal baseline?
2. Is four hours the entire history the model uses?
3. Which range is used to check the anomalous point ratio?
4. What role does `recovery_window` play?

Three suitable weekly cycles are required; `query_window` serves display context in this structure, `alert_window` is the evaluation range, and `recovery_window` is for recovery.

### Part D: Compare Algorithms

Choose one segment with repeating rhythm and one with a baseline shift. Compare basic, agile, and robust on the same query.

Record:

- How readable is the expected band?
- Which normal fluctuations are flagged?
- Which actionable incidents or changes are detected?
- How is the new baseline adapted to?
- Is there enough history for a fair comparison?

Do not pick by the prettiest visual; pick by operational question and outcomes.

### Part E: Draft a Notification Design

Write a notification for a traffic-drop scenario:

```text
Group and scope:
Deviation direction: below
Evaluation window:
Anomalous point ratio:
Seasonality and model:
Impact signals to cross-check:
Source query, dashboard, and runbook links:
Owner:
```

If testing delivery, use only authorized sandbox destinations. Testing the delivery path does not substitute for validating anomaly quality and historical data.

## 16. Self-Check Questions

1. How does anomaly detection differ from an absolute threshold in the question it asks?
2. Why does being outside the band not automatically mean an incident?
3. How much minimum seasonal history do hourly, daily, and weekly require?
4. Does a metric existing for three weeks prove every region has suitable history?
5. How does basic differ from agile and robust regarding seasonality?
6. What benefits and trade-offs come from fast adaptation to a new baseline?
7. How do deviations differ from a critical threshold of 0.8?
8. How does `query_window` differ from `alert_window` and baseline history?
9. Why must `count_default_zero` be based on the data contract?
10. What does a time zone solve, and what special schedules does it not solve?
11. When history contains deployments or major architectural changes, what must be checked?
12. What evidence is needed before promoting an anomaly monitor to a critical operational signal?

A reliable anomaly monitor requires properly scoped history, meaningful seasonality, an explainable configuration, and responses tied to impact. When those conditions are not yet met, waiting for more data and maintaining suitable interim monitoring are part of good operational design.
