# Targets, Time Windows, and the Impact of Low Traffic

An internal API receives only 20 requests in a day. Nineteen requests succeed and one fails, so the success ratio is 95%. Another API receives one million requests with that exact same single error and achieves 99.9999%.

Same absolute error count, vastly different ratios. To choose an SLO and interpret results accurately, you must simultaneously examine **the target, the time window, the number of counted events, and the impact of each bad event**.

In Datadog, a percentage on the SLO page only makes sense when readers know the measurement and scope behind it. This lesson shows how to select targets and windows, explain fluctuations under low traffic, and connect results to investigation data and operational decisions.

After this lesson, you can:

- Distinguish an SLO target, an SLO window, and an alerting window.
- Calculate the impact of a single error when the denominator is small.
- Compare the same set of errors across different windows.
- Distinguish zero requests from missing telemetry.
- Choose ways to add signals without distorting SLI semantics.
- Document a specification clear enough to configure and review an SLO in Datadog.

All services, numbers, thresholds, and schedules in this lesson are self-constructed examples. They are not default targets for every system.

## 1. Setting a Target on a Clear Measurement

### 1.1. Target and Window Must Go Together

An SLO sets a target ratio for an SLI over a period of time. Datadog supports rolling target windows of 7, 30, and 90 days. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

Example:

> Over the past 30 days, at least 99.9% of valid requests to the production report-export API must complete successfully.

To put that statement into practice, you also need to know:

```text
Service: report-export-api
Environment: prod
Event: one valid report export request
Measurement point: final outcome of the request
Good: completes with accurate output per service definition
Bad: remaining requests in the counted set
Target: 99.9%
Window: past 30 days
```

If report export is an asynchronous job, decide whether "complete" means when the API accepts the job or when the report is actually ready. Those two points protect two different outcomes.

### 1.2. Targets Must Reflect User Impact

Choosing an SLO requires agreement between those who understand product needs and those responsible for operations. An SLO also needs to drive prioritization decisions and be reviewed under a clear process. [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/).

For an API with few users, one failure might be:

- A test report that can easily be rerun.
- A reconciliation job that must complete before a critical deadline.
- A non-repeatable action lacking safeguards.
- A request that ran slow yet finished before the deadline.

Low volume does not mean low criticality. Understand the consequences before deciding how many bad events can be tolerated.

### 1.3. A Target Is Not Merely Choosing the Number of Nines

Compare two objectives over the same 1,000 events:

```text
99% target:
  allowed bad portion = 1%;
  equivalent to 10 events out of 1,000.

99.9% target:
  allowed bad portion = 0.1%;
  equivalent to 1 event out of 1,000.
```

Raising the target shrinks the tolerance margin and increases demands on design, resilience, and change management.

Do not pick a target just because it looks impressive on a dashboard. Translate it into bad-event counts under typical traffic, then check whether that fits user experience and operational capacity.

## 2. Understanding SLI Jumps When the Denominator Is Small

### 2.1. Formula for Event-Based SLIs

Given a classified set of events:

```text
N = G + B

G: good events.
B: bad events.
N: total counted events.

SLI% = 100 × G / N
     = 100 × (1 - B/N), when N > 0.
```

Datadog's metric-based SLO calculates from total good events and total counted events. When creating a new one via the UI, Good events and Bad events determine Good / (Good + Bad). [Datadog Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

A single bad event in a set of `N` events accounts for:

```text
100 / N percentage points.
```

This is the magnitude of one event's contribution to the ratio for the denominator considered.

### 2.2. The Same Single Error Across Different Denominators

| Total Events N | Bad Events B | SLI | How Many Percentage Points Is One Error? |
| --- | --- | --- | --- |
| 20 | 1 | 95% | 5 |
| 100 | 1 | 99% | 1 |
| 1,000 | 1 | 99.9% | 0.1 |
| 10,000 | 1 | 99.99% | 0.01 |
| 1,000,000 | 1 | 99.9999% | 0.0001 |

"Drop by 5 percentage points" describes going from 100% to 95%. It differs from saying a 5% drop in a relative comparison.

When traffic is low, results can fall from 100% below target after just one event. That matches the math; it is not evidence of a tool bug.

### 2.3. An Error Budget Can Be Smaller Than One Event

For a target ratio `T`:

```text
Event-count budget = N × (1 - T)
```

If `T = 99.9% = 0.999` and `N = 20`:

```text
Budget = 20 × 0.001 = 0.02 events.
```

This does not mean a request is allowed to fail 2% and still count as good. Events in the example are discrete units: either Good or Bad.

Because the budget on this dataset is less than one, a single bad event already exceeds the allowed portion:

```text
Budget used = 1 / 0.02 × 100 = 5,000%.
Budget remaining = 100% - 5,000% = -4,900%.
```

A large negative budget figure can appear from just one error. Read it alongside `B = 1` and `N = 20`, rather than interpreting the budget percentage alone as a massive incident by event count.

### 2.4. How Many Events Are Needed to Absorb One Error Within Tolerance?

With one error and an SLO specification requiring a good ratio of at least `T`:

```text
1/N ≤ 1 - T

Therefore:
  N ≥ 1/(1 - T)
```

| Target | Minimum Events in Theoretical Math for One Error Not to Exceed Tolerance |
| --- | --- |
| 99% | 100 |
| 99.9% | 1,000 |
| 99.95% | 2,000 |
| 99.99% | 10,000 |

This is a mathematical relationship from the specification, not a minimum traffic threshold enforced by Datadog or a guarantee of future quality.

When the denominator is smaller than that level, the corresponding target means that event set must have zero errors to pass. Teams should be aware of this when choosing targets for rarely used endpoints.

### 2.5. One Bad Event Is Still an Event That Happened

If the data source recorded all 20 requests and one failed, 95% is the accurate observed ratio for that set. Do not call the result "wrong because the sample is small."

What requires caution is generalizing from a small event set to the service's future capability or to unobserved populations.

Separate two statements:

```text
Observed:
  19/20 requests were good within this scope and time.

Not proven:
  the service will have exactly a 95% good ratio in all future windows.
```

Likewise, 20/20 good does not prove the service cannot fail.

## 3. Choosing Windows Based on the Question to Answer

### 3.1. Short Windows Show Recent Fluctuations More Clearly

A short window holds less history. If traffic is relatively steady, it also typically holds fewer events.

For a new error:

```text
Short window:
  the new error makes up a larger share of the small set.

Long window:
  the new error may make up a smaller share of the large set.
```

However, do not assume a longer window always has a higher ratio. It may hold more old incidents and yield a lower ratio.

### 3.2. Comparing the Same Error Across 7, 30, and 90 Days

Suppose the service receives exactly 20 events per day and experiences one error in the past seven days. Across the full 90 days, there are no other errors.

| Window | N | G | B | SLI | Budget at 99.9% Target |
| --- | --- | --- | --- | --- | --- |
| 7 days | 140 | 139 | 1 | About 99.2857% | 0.14 events |
| 30 days | 600 | 599 | 1 | About 99.8333% | 0.6 events |
| 90 days | 1,800 | 1,799 | 1 | About 99.9444% | 1.8 events |

For that exact same error:

```text
At 7 days:
  budget used ≈ 714.29%.

At 30 days:
  budget used ≈ 166.67%.

At 90 days:
  budget used ≈ 55.56%.
```

The 99.9% objective misses in 7 and 30 days yet passes in 90 days in this example. These conclusions describe three different datasets.

Do not use the 90-day result to dismiss an error that just impacted users. It only indicates that the error sits within the aggregate margin of the long window.

### 3.3. Extending Windows Has Benefits and Limits

When choosing a longer window, teams can:

- Gather more events to observe on low-usage services.
- Cover more operational cycles.
- Evaluate cumulative impact over an extended span.

At the same time:

- New errors can be masked by large volumes of past good events.
- Old incidents stay in the result longer.
- New behavioral changes may not stand out clearly.
- Data before and after architectural changes may be merged together.

A long window does not replace monitoring current health. A service experiencing an outage must still be detected even when the 90-day SLO passes.

### 3.4. Windows Must Contain Meaningful Operational Cycles

Suppose a reporting service is heavily used on weekdays and barely used on weekends. Two spans of equal length containing different numbers of business days can have different denominators.

Rolling windows and calendar periods serve different views; choose according to decision needs and service usage cadence. [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/).

In Datadog, do not confuse:

```text
Past 30 days:
  rolling target window.

Current month or previous month:
  calendar reporting period teams may want to reconcile separately.
```

When capturing numbers, record the timestamp and timezone. "99.9% this month" cannot automatically be treated as the same measurement as "99.9% over the past 30 days."

## 4. Rolling Windows Can Change SLIs Even Without New Errors

### 4.1. Old Good Events Age Out of the Window

Consider two hypothetical snapshots:

```text
Time A:
  G = 999
  B = 1
  N = 1,000
  SLI = 99.9%.

Later:
  900 old good events leave the window.
  No new events arrive yet.
  The error remains inside the window.

Time B:
  G = 99
  B = 1
  N = 100
  SLI = 99%.
```

The SLI dropped without any new errors. The reason is that the evaluated dataset changed.

This can occur on low-activity services after a burst of heavy usage. When investigating, inspect Good, Bad, and total events over time rather than looking only at the percentage line.

### 4.2. Old Errors Age Out of the Window

If the last error leaves the window while good events remain, the SLI can return to 100%.

That is a change in the history inside the window. It does not by itself prove the team just fixed a bug at the moment the percentage rose.

A record should state clearly:

```text
SLI changed due to:
  new data;
  old data aging out of the window;
  or a scope/measurement change.
```

### 4.3. Increasing Traffic Does Not Fix Past Errors

If many good requests arrive after an error, the overall ratio may rise. Still, the bad request that already happened remains an outcome to explain.

Do not generate traffic just to dilute the denominator. The goal is improving serving capability and reducing user impact; ratio changes should accompany data on causes and service behavior.

## 5. Separating Three Window Types in Operational Design

### 5.1. SLO Window

This is the interval over which the target evaluates cumulative quality:

```text
Example:
  at least 99.9% good events over the past 30 days.
```

It ties to how the team assesses quality and manages the error budget.

### 5.2. Alerting Window

Alerts can look at recent data to spot error levels threatening quality. Burn-rate alerts in Datadog use long and short windows to check budget consumption speed. [Datadog Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/).

Design example:

```text
SLO:
  30-day target.

Alert:
  inspects recent trends across dedicated windows.
```

Changing the alerting window does not automatically change the 30-day target. Changing the target alters budget meaning and how error levels are normalized.

### 5.3. Display and Investigation Ranges

A dashboard may show 24 hours, while the SLO uses 30 days. A logs table may be opened for the exact 10 minutes around an error.

All three scopes can be valid together, yet should not be read as one:

| Scope | Question |
| --- | --- |
| SLO target window | Does cumulative quality meet the agreement? |
| Alerting window | Are there signs requiring action near the present time? |
| Investigation range | What happened around a specific event or period? |

When reconciling across tools, note which window type is in use. This simple step prevents many apparent numerical discrepancies.

## 6. Distinguishing Low Requests, Zero Requests, and Missing Data

### 6.1. Few Requests with Complete Data

Example:

```text
Gateway source confirms 20 requests.
SLI metric records 19 Good and 1 Bad.
No signs of data loss.

Valid conclusion:
  observed ratio is 95% across 20 requests.
```

A small set makes the ratio sensitive to individual events, yet you still have data on the requests that occurred.

### 6.2. No Requests in Scope

Example:

```text
G = 0
B = 0
N = 0
```

The division `G/N` is undefined. Do not assign 100% just because there are no Bad events, nor 0% just because there are no Good events.

A reasonable operational message could be:

> In this period there were no eligible events to compute a ratio. Check other readiness signals if you need to know whether the service can serve requests.

The service might be completely healthy with no active users. Or it might be down so requests never reach the measurement point. A ratio over an empty set cannot distinguish those two scenarios.

### 6.3. Activity Exists but Telemetry Did Not Record Enough

Example:

```text
Gateway records 100 requests.
SLI metric records only 20 total.
Part of the ingestion path was interrupted.

Insufficient basis:
  using the ratio over 20 to claim quality across all 100 requests.
```

Check reference sources, measurement points, and filters before concluding data is missing. Two sources can also differ due to retries, test traffic, or event definitions.

### 6.4. SLO Type Affects How Missing Data Enters the Result

Datadog handles missing data differently: metric-based skips missing portions; monitor-based depends on monitor configuration; Time Slice counts missing portions as uptime. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Thus, changing the SLO type can alter figures even when real quality has not changed.

In particular, Time Slice evaluates metric conditions per time slice and currently counts slices lacking data as uptime. [Datadog Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/). If an endpoint only runs a few times a day, explain the meaning of slices without observations before using the result to claim serving availability.

### 6.5. Track Measurement Completeness Separately from Service Quality

A dashboard for a low-traffic service should contain at least:

| Signal | Question Supported |
| --- | --- |
| Good, Bad, and total events | How many real observations occurred in the window? |
| Traffic from a reference source | Is the SLI measurement missing activity? |
| Collection pipeline health | Are there telemetry interruptions? |
| Active check results | When no users are present, does the service respond to probes? |
| Error logs and traces | How did a bad event occur? |

Not every signal needs to live in the same SLO denominator. Each signal has its own role and limitations.

## 7. Low Traffic and Alerting Must Be Designed Together

### 7.1. A Single Error Can Produce a Very High Recent Error Ratio

Google SRE notes that rate-based alerting can be sensitive to single events on low-traffic services; responses must consider the real impact of one failed request. [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/#low-traffic-services-and-error-budget-alerting).

Manual calculation example for an alerting window:

```text
Recent total requests: 20
Bad:                   1
Error ratio:           1/20 = 0.05 = 5%

SLO target:            99.9%
Ideal bad allowance:   0.1% = 0.001

Observed burn rate:
  0.05 / 0.001 = 50
```

Burn rate is the observed error ratio divided by the allowed error ratio under the target. [Datadog Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/).

The number 50 is large, yet the underlying data is still one failure out of 20 requests. Bring both pieces of information into the investigation.

### 7.2. A High Ratio Does Not Automatically Dictate Paging

A report error might be fixed by rerunning the next day; a single error on a critical action might require immediate action.

When designing notifications, separate:

```text
Measurement:
  the bad event is still recorded accurately in the SLI.

Response:
  determine urgency, recipient, and action
  based on impact, recoverability, and deadlines.
```

You do not need to delete events from the SLO to avoid paging. Nor should you ignore low-count errors merely to cut notification volume.

### 7.3. Minimum Volume Conditions Can Create Blind Spots

Suppose an alert design requires at least 100 requests in 10 minutes. The actual service only gets 20 requests an hour.

When the service fails completely, it may never meet that volume condition. The ratio alert stays blocked even though every real request failed.

Before using a minimum threshold, simulate:

- Very low traffic where all requests fail.
- One critical request failing.
- Zero requests because users are off-hours.
- Zero requests because of an error upstream of the measurement point.
- Metric source losing data.

If choosing a traffic gate, pair it with another protective signal and an owner for what falls outside that condition.

This is a design principle, not a claim that every Datadog SLO alert type provides a built-in "minimum requests" input.

### 7.4. Longer Alerting Windows Also Have Limits

Increasing the observation span gathers more events and dampens single-request swings. However, new errors can take longer to stand out, and old errors can hold notifications open longer.

In Datadog, burn-rate alerts check both long and short windows against configured thresholds. [Datadog Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/). Even with multiple windows, each window needs a meaningful signal for the service's traffic.

Do not copy thresholds from an API serving millions of requests onto a job running only a few times without checking representative scenarios.

### 7.5. Keep Notifications Informative Enough to Interpret

Human-readable message template, not Datadog variable syntax:

```text
Report export — error ratio elevated in recent period

Scope: report-export-api / prod.
Observations: 20 requests.
Good: 19.
Bad: 1.
Observed SLI: 95%.
SLO target and window: 99.9% / 30 days.
Alerting interval: record separately.
Impact: report export request did not complete.
Action: open request logs/traces, determine rerun capability and deadline.
Owner: reporting team.
```

An alert saying only "burn rate 50" leaves responders struggling to assess the situation. Counts and event types connect percentages to concrete impact.

## 8. Choosing Appropriate Measures Instead of Merely Smoothing Ratios

### 8.1. Keep Event Measurement If It Reflects the Experience

If every report export request is an outcome users care about, a per-request SLI remains meaningful despite low volume.

You can maintain:

```text
Event-based SLO:
  reflects real request outcomes.

Supplementary signals:
  readiness checks, specific errors, and completion deadlines.

Response policy:
  matches the impact of each failure.
```

A small denominator is a property to understand, not an automatic reason to abandon the measurement.

### 8.2. Add Active Checks When Observation Gaps Exist

Synthetic tests can execute a representative journey to catch failures before real users arrive. However, artificial traffic cannot cover every state and can mask user errors if mixed improperly into an overall ratio. [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/#generating-artificial-traffic).

Design example for Report Export:

```text
User signal:
  real export results in production.

Synthetic signal:
  export a test report using prepared data and account.

Distinction:
  traffic_type:real
  traffic_type:synthetic
```

These tags are an illustrative convention. Ensure actual instrumentation records them and filters apply them properly.

### 8.3. Do Not Mix Artificial Traffic to Dilute Real Errors

Example:

```text
Real users:
  19 Good, 1 Bad.
  SLI = 95%.

Synthetic:
  10,000 Good, 0 Bad.

If arbitrarily combined:
  Good = 10,019
  N = 10,020
  SLI ≈ 99.9900%.
```

The combined ratio looks very high while real users still hit one failure in 20 requests. Explain clearly what any aggregation represents before using it as an SLO.

A transparent way to read them is displaying the two signals separately. If the organization genuinely wants a combined measurement, re-agree on the specification and weights for each event type.

### 8.4. Synthetics Also Have Their Own Alerting Model

Synthetic monitors evaluate results across time, retries, and location conditions; a single failed run is not identical to an ALERT interval. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

When adding Synthetics, document:

- Journey or endpoint tested.
- Test data and account used.
- Run frequency and locations.
- Failure criteria and timeouts.
- Real-user scenarios not covered by the test.

Increasing test frequency carries execution cost and generates more data. Pick run cadence based on required detection time and system impact, not just a desire for a large denominator.

### 8.5. Combine Services Only When Quality Semantics Match

You can consider grouping requests related to the same function or failure domain. Google SRE also notes a limitation: total failure of a small component can be masked inside a large aggregate ratio. [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/#combining-services).

Self-constructed example:

```text
Common task:
  9,990 good requests / 10,000 requests.

Critical but rarely used task:
  0 good requests / 10 requests.

Total:
  9,990 / 10,010 ≈ 99.8002%.
```

Readers looking only at the total ratio may miss that the second task is failing 100%. If combining, retain group breakdowns and dedicated signals for the function to protect.

### 8.6. Revisit Targets or Product Behavior via Explicit Decisions

If every minor error drains the budget yet the impact recovers easily, the team may need to revisit the target or request handling mechanics.

Options to analyze:

| Option | What It Can Improve | Limitation to Keep in Mind |
| --- | --- | --- |
| Longer window | Adds more observations | Can mask new developments |
| Different target | Tolerance better aligned to impact | Changes quality expectations |
| Controlled retries | Reduces transient error impact | Must verify operations can safely repeat |
| Fallback or reprocessing | Keeps requests completing | Must measure deadlines and final outcomes |
| Active checks | Improves detection during low user activity | Only covers designed journeys |
| Combining related scopes | Creates shared signal for a function | Can mask small groups |

Do not apply an option simply to make a dashboard greener. The aim is changing user outcomes or response workflows appropriately while keeping measurement honest.

## 9. Target Precision Must Align with SLO Type

### 9.1. Decimal Places Do Not Create More Events

Metric-based SLOs allow targets up to three decimal places. Monitor-based target precision depends on the window. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#setting-slo-targets).

However, entering 99.999% does not give a 20-request service 0.001-percentage-point resolution in observed ratios. On a discrete set of 20 requests, one event still shifts the ratio by five percentage points.

Separate:

```text
Configuration precision:
  how finely the tool lets you enter a target.

Data resolution:
  how much a single event or time interval
  shifts the result.

Decision significance:
  what the team can do when the result changes.
```

### 9.2. Time-Based Targets Have Different Tolerance Units

Suppose a time-based SLO over a full 30 days, with no excluded intervals:

```text
Total = 43,200 minutes.
99.9% target:
  budget = 43.2 minutes.
```

A 99.9% request SLO over 600 requests, meanwhile, has a 0.6-request budget. Both budgets share the same percentage yet differ in unit and formation.

Do not switch from requests to time merely because 43.2 minutes looks easier to manage. Check which type represents the outcome to protect.

### 9.3. A 100% Target Must Be Understood Alongside Budget Limits

Datadog requires targets below 100% when using error budgets; a 100% target creates a zero budget and division-by-zero issues in SLO alert evaluation. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#setting-slo-targets).

A very strict product requirement must still be protected through design and controls. Entering 100% does not solve detection or recovery for a rarely executed job.

## 10. Workflow for Choosing Targets and Windows in Datadog

### 10.1. Prepare Documentation with Real Data

Before configuring, gather for the exact scope:

```text
Service and user group.
Eligible event definition.
Good and Bad conditions.
Measurement point and telemetry source.
Event counts by hour/day/week.
Low-traffic or zero-traffic periods.
Error patterns and impact per type.
Owner and action when quality drops.
```

You do not need to capture every dimension into metrics. Pick tags that define scope accurately and investigate critical groups; avoid over-splitting into tiny buckets with too few events and no corresponding decision need.

### 10.2. Test Candidate Options Before Saving

For each candidate target and window, record:

| Field | Example to Fill |
| --- | --- |
| Target | 99%, 99.9%, or agreed level |
| Window | Suitable 7, 30, or 90 days |
| Observed N | Actual events in each window |
| Observed B | Bad events |
| Single-error impact | 100/N percentage points |
| Absolute budget | N × (1 - T) |
| Limitations | Activity cycles, missing data, small groups |
| Action | Investigate, improve stability, or urgent response per impact |

Actual observed counts matter more than average forecasts. An average of 20 requests/day might come from 600 requests on one day followed by 29 days of inactivity.

### 10.3. Configure and Read Multiple Windows Together

For a metric-based SLO:

1. Select the source and Good/Bad queries under the same specification.
2. Keep the same service, environment, and traffic type scope.
3. Choose the target and window explained by event counts.
4. If using multiple window targets, state each one's role clearly.
5. Open details to inspect each window alongside Good, Bad, and total.
6. Note missing-data periods before using the result for reporting.

A primary target for long-term decisions can be read alongside a shorter window to watch fluctuations. Do not treat different windows like votes just to pick the most flattering number.

### 10.4. Design Alerts After Understanding the Measurement

Error budget alerts monitor the percentage of budget consumed. [Datadog Error Budget Alerts](https://docs.datadoghq.com/service_level_objectives/error_budget/). Under low traffic, compare expected thresholds against single-error, sustained-error, and no-data cases.

A review schedule could include:

```text
After the first error:
  check counts, notification behavior, and real impact.

After one usage cycle:
  check if traffic matches initial assumptions.

After product changes:
  check if event definitions and targets remain appropriate.
```

You do not need to induce faults in production to make these comparisons. Use historical data, sample datasets, or authorized test environments.

## 11. Practice Exercise: A Rarely Used Report Export Service

### 11.1. Input Data

Suppose `report-export-api` has:

```text
7 days:
  N = 140, B = 1.

30 days:
  N = 600, B = 1.

90 days:
  N = 1,800, B = 1.

The same single error sits inside all three windows.
All remaining events are good.
Data source is assumed complete for this calculation.
```

Complete the following:

1. Calculate the SLI of each window.
2. Calculate the budget at a 99.9% target.
3. State which windows meet the specification and which miss.
4. Explain why the three results do not contradict one another.
5. Write one limitation of using the 90-day result to assess current health.

### 11.2. Adding Business Impact

The failure was a report due by 17:00. The user can rerun it, taking 20 minutes.

Write two options:

```text
Option A:
  measure success of each individual call.

Option B:
  measure whether the final report is ready before the deadline.
```

Both options can be useful, yet they protect two different outcomes. Identify which data sources can accurately observe each outcome.

If retries occur, do not count every successful retry as a new user just to inflate the denominator of a final-job objective.

### 11.3. Adding a Zero-Traffic Period

Suppose weekends have no real requests. Distinguish:

```text
No genuine demand.
Pre-gateway failure preventing requests from reaching the measurement point.
Telemetry stopped sending.
```

For each scenario, name at least one signal that helps check it. You can use reference traffic sources, ingestion heartbeats, or Synthetic tests, depending on architecture.

### 11.4. Testing an Alert Proposal

Someone proposes:

> Only alert on error ratio when there are at least 1,000 requests in the past hour.

Relative to 20 requests/day traffic, explain:

- Will that condition ever be met during normal operation?
- How would a complete outage be detected?
- Is a separate response flow needed for failures not finishing before the deadline?

You do not need to pick a generic replacement threshold. Point out what data and decisions are missing to design an appropriate threshold.

### 11.5. Handoff Output Template

```text
SLO: Report export completion.
Scope: report-export-api / prod / real requests.
Definition: specify per-call or per-final-outcome.
Target and window: explained selection.
Observations: N and B in each window.
Single-error impact: percentage and user meaning.
Missing data: how detected and handled.
Supplementary signals: readiness checks and deadlines.
Notifications: recipients, urgency, and response steps.
Limitations: uncovered groups or scenarios.
Owner and review date: state clearly.
```

## 12. Interpretation Mistakes to Avoid

| Misconception | Proper Reading |
| --- | --- |
| "One error is noise because the service has few users" | Check impact and correctness of the event |
| "95% on 20 requests is an unreliable calculation" | It is the ratio of the observed set; the limit lies in broader inference |
| "20/20 successes prove the service is always good" | Have not observed all scenarios or the future |
| "Longer windows always make SLOs look better" | They can also contain older errors |
| "No requests means 100%" | Ratio over an empty set is undefined |
| "No metrics means no users" | Could be collection disruption or failure before measurement point |
| "Few absolute errors means plenty of budget left" | Budget depends on target and denominator |
| "Changing alert window changes SLO window" | Two scopes answer two different questions |
| "Adding passing Synthetics improves real-user SLO" | Mixing traffic types distorts combined ratio meaning |
| "A minimum request gate always safely reduces noise" | Can mask outages in very low-traffic services |
| "More granular tags always make measurements better" | Group by real decision needs and achievable observability |
| "A higher target is always better" | Balance needs, tolerance, and maintainability |

When reading a low-traffic SLO, place four facts next to the percentage: **event count, error count, window, and impact**. Together, they help teams use Datadog to evaluate quality honestly and choose responses that fit users.
