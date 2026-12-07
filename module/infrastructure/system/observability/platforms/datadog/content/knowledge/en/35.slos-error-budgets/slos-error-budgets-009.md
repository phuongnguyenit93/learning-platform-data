# Handling Missing Data, Maintenance, and Status Corrections

A scheduled maintenance window was announced in advance and monitors are muted, yet the SLO still drops. On another service, telemetry disappears for ten minutes while the SLO stays high. Both situations can match the configurations in use.

To interpret accurately, separate three questions:

1. Is observation data complete?
2. Which notifications should be silenced during maintenance?
3. Which intervals are adjusted in the SLO calculation under quality policy?

**Missing data relates to measurability; downtime relates to notifications; status correction changes how the SLO is calculated.** They can happen at the same time, yet do not substitute for one another.

This lesson guides handling all three in Datadog, including differences among metric-based, monitor-based, and Time Slice SLOs. Examples help verify numerators, denominators, and scopes before using results for reporting or prioritizing work.

After this lesson, you can:

- Distinguish missing traffic from missing telemetry.
- Read missing-data rules for each SLO type.
- Prepare maintenance records with clear scope.
- Calculate the impact of status corrections.
- Select one SLO or a tag-matched set of SLOs while understanding affected scope.
- Save evidence and reconcile results after adjustments.

Service names, tags, figures, and change IDs in this lesson are self-constructed examples. The lesson does not perform actions on a real Datadog organization.

## 1. Separating Observation, Notification, and Quality Calculation

### 1.1. One Time Interval Has Multiple Layers of Meaning

Suppose the Checkout team upgrades a database from 22:00 to 22:30:

```text
Work:
  planned database change.

Service:
  may be slow or fail during part of the window.

Observation:
  metrics, logs, and traces may remain complete,
  or an ingestion source may be interrupted.

Notifications:
  some monitors are muted by scope.

SLO:
  with or without correction depending on agreed policy.
```

Knowing work was scheduled is not enough to infer how the SLO calculates. Knowing no alert fired is not enough to conclude there was no impact.

### 1.2. Distinction Table

| Concept | Primary Question | Evidence to Inspect |
| --- | --- | --- |
| Missing data | Are there enough observations to evaluate? | Telemetry sources, reference traffic, last datapoint timestamp |
| Maintenance window | Where and when do planned work and known impact sit? | Change record, scope, owner, actual timestamps |
| Monitor downtime or mute | Which notifications are paused? | Monitor selector, group scope, effective schedule |
| SLO status correction | Which interval is treated differently in SLO math? | Target SLO, correction schedule, category, and reason |
| Actual incident | How were users impacted? | Errors, latency, business outcomes, and investigation data |

An action may be valid at one layer without resolving another. For instance, fixing Agent connectivity restores data; it does not erase failed requests users experienced.

### 1.3. Do Not Treat High Results as Sole Evidence

A high SLO can come from good quality, a small denominator, incomplete data, or active corrections. Read it alongside the measurement definition and exceptions.

A useful report should answer:

```text
What is the observed quality?
Were any intervals insufficiently observed?
Were any intervals adjusted by policy?
How do those affect the conclusion?
```

## 2. Classifying Missing Data Before Choosing How to Handle It

### 2.1. No Genuine Demand

A report-export endpoint may receive no requests over the weekend. Having zero events in scope does not by itself mean a service failure.

For a request-based SLI:

```text
G = 0
B = 0
N = G + B = 0
```

The division `G/N` is undefined. To know whether the service can respond when users are absent, you need another signal such as active checks or appropriate component health.

### 2.2. Users Are Active but Telemetry Does Not Arrive

Example:

```text
Gateway shows requests arriving.
Application has request logs.
Metric used for the SLO stops receiving new points.
```

Investigative hypotheses might include:

- Telemetry delivery path interrupted.
- Collection configuration changed.
- Metric or tag renamed.
- Filter selects only a subset of data.
- Data arrives delayed relative to the viewed time.

Hypotheses must be tested with evidence. Do not immediately apply a correction when spotting a gap.

### 2.3. Service Outage Stops Data Too

If a process that both serves requests and emits heartbeats stops, missing heartbeats may signal a real outage.

Conversely, a metric emitted only on errors can stay silent while the system runs normally. "No new points" means different things depending on the source.

Specifications should record:

```text
Is the source expected to report continuously?
If there is no traffic, does the source emit zero?
Does the measurement point sit upstream or downstream of failure points?
What independent source confirms actual state?
```

### 2.4. Initial Diagnostic Table

| Observation | Next Question |
| --- | --- |
| Both Good and Bad disappear | Are there real requests, is the collection pipeline running? |
| Only Bad disappears | Are errors gone, or did Bad classification break? |
| Only one region loses data | Did that region's service, tags, or integration change? |
| Monitor stays ALERT for a long time | Is new data still arriving, or is it retaining old status? |
| SLO jumps to 100% after a gap | Which events are being counted vs. skipped? |

This table aids data investigation; it does not automatically decide whether a gap is Good or Bad.

## 3. Missing Data Is Calculated Differently by SLO Type

### 3.1. Brief Comparison

Datadog handles missing data by type: metric-based skips missing portions, monitor-based follows the source monitor, Time Slice counts missing data as uptime. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

| Type | What Must Be Checked Before Interpreting |
| --- | --- |
| Metric-based | Do Good/Bad counts reflect all events? |
| Monitor-based | What does the monitor do when the query has no data? |
| Time Slice | Were slices counted as uptime solely due to missing data? |

Calculation rules are tool behaviors. They do not prove actual user experience during intervals lacking observation.

### 3.2. Metric-Based: Results Reflect Only Recorded Events

Example:

```text
Metric SLO records:
  9,900 Good
  100 Bad
  Total 10,000
  Ratio = 99%.

Reference source shows:
  additional activity was not completely recorded.
```

You can state the ratio on the 10,000 recorded events is 99%. There is insufficient basis to claim that is the ratio for all real activity until the missing part is understood.

Do not inject Good events to fill gaps. Fix the measurement source and note the limitation for the under-observed period.

### 3.3. Monitor-Based: Read On Missing Data

For metric monitors, missing-data choices map to SLOs as follows. [Migrating to On Missing Data Configuration](https://docs.datadoghq.com/monitors/guide/on_missing_data/).

| Setting | Calculation in SLO |
| --- | --- |
| Show OK | Uptime |
| Show NO DATA | Uptime |
| Show NO DATA and notify | Downtime |
| Show last known status | Follows previous status |
| Evaluate as zero | Follows zero compared against threshold |

Example:

```text
Error count > 10:
  zero does not exceed that threshold.

Heartbeat count < 1:
  zero meets that failure condition.
```

Therefore, "evaluate as zero" has no fixed good or bad meaning. Check what the monitor measures.

Older API monitors may still use `notify_no_data`; do not assume they have been migrated to `on_missing_data`. [Migrating to On Missing Data Configuration](https://docs.datadoghq.com/monitors/guide/on_missing_data/).

### 3.4. Time Slice: Uptime in Math Does Not Equal Observed Good

Time Slice SLOs currently count missing data as uptime while displaying missing stretches in gray on the timeline. [Datadog Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/).

Suppose a low-traffic service has no metric values in many slices. Before reporting high uptime, check:

- Is the metric source expected to appear continuously?
- Can the quality condition be evaluated without requests?
- Are there independent readiness checks?
- Which user scope is uncovered by the measurement?

A time-based measurement choice must carry clear meaning both during traffic and during no-traffic periods.

### 3.5. Service Checks and Synthetics Have Specific Details

A service check monitor that ignores missing data counts as good; configuring it to alert on missing data counts as bad. When a Synthetic test is paused, monitor-based SLOs exclude that pause gap from calculation. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

If the team pauses tests during maintenance, log the pause window and who re-enables them. Do not let a test-execution change become an undocumented exception in quality reports.

## 4. Maintenance Must Be Documented Before Adjusting Indicators

### 4.1. A Maintenance Record with Sufficient Context

Example:

```text
Change: CHG-DEMO-073
Work: upgrade Checkout database
Service: checkout-api
Environment: prod
Region: ap-southeast-1
Planned window: 22:00–22:30 Asia/Ho_Chi_Minh
Expected symptom: elevated latency and connection errors during cutover
Owner: Checkout team
Validation: traffic resumes, test transaction succeeds,
            no new connection errors within verification scope
SLO treatment: recorded separately per agreed policy
```

Do not use the word "maintenance" to casually expand adjustment time or scope. Planned work can still cause unexpected impacts needing response.

### 4.2. Muting Only Silences Notifications

Downtime mutes notifications while letting the monitor keep transitioning states. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/). Muting a monitor does not alter monitor-based SLO calculations. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Example:

```text
22:00: downtime starts.
22:05: monitor enters ALERT.
22:20: monitor returns to OK.
22:30: downtime ends.
```

Without a correction or other exemption, that ALERT duration remains data counted in the SLO. Knowing about failures beforehand does not turn failures into good outcomes.

### 4.3. Mute Scope and Correction Scope Must Be Reconciled Separately

Downtime selects monitors and can filter group scope. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Suppose the team only mutes:

```text
checkout-api / ap-southeast-1
```

While the SLO chosen for correction may cover:

```text
checkout-api / all production regions
```

Do not assume picking the same service name makes both scopes equal. Before applying a correction, understand which SLOs it affects and which population those SLOs measure.

If a global SLO includes regions serving normally, adjusting the entire window can alter data outside the maintenance.

### 4.4. Work Completion Differs from Data Returning

After maintenance, verify separately:

```text
Service:
  is it functioning properly?

Telemetry:
  is new data arriving with full scope?

Notifications:
  which downtimes are still active?

SLO:
  did the correction end at the right boundary?
```

A green dashboard while telemetry has not fully recovered is insufficient proof of completion.

## 5. Status Corrections Change Calculation, Not Reconstruct Data

### 5.1. Purpose and Limits

SLO status corrections allow special handling of intervals such as planned maintenance or out-of-hours periods per policy. They affect SLO status and error budget. [Datadog SLO Corrections API](https://docs.datadoghq.com/api/latest/service-level-objective-corrections/).

Corrections do not recreate lost requests, fix logs, or repair broken dependencies. A correction for a telemetry gap is a reporting decision; observability repair work is still required.

### 5.2. Three SLO Types Have Three Calculation Rules to Remember

| SLO Type | Effect of Correction |
| --- | --- |
| Metric-based | Drops both Good and Bad during correction interval |
| Monitor-based | Excludes correction time interval from calculation |
| Time Slice | Treats correction interval as uptime |

This is the official difference across types. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Do not summarize loosely as "correction turns everything into success." That wording is wrong when data is dropped from numerator and denominator.

### 5.3. Separate Four Decisions in One Record

```text
1. Reason:
   maintenance, outside business hours, deployment, or other.

2. Scope:
   which SLOs are affected?

3. Timing:
   exact interval and timezone.

4. Usage:
   why that interval is handled separately
   and what report readers need to know.
```

The right category is not enough if the timing or target SLO is wrong.

## 6. Calculating Corrections for Metric-Based SLOs

### 6.1. Dropping Both Good and Bad Events

Suppose an observation window has:

```text
Window total Good: 9,800
Window total Bad:    200
Total:            10,000
Initial SLI:         98%
```

Inside the correction interval:

```text
Good: 1,850
Bad:    150
Total: 2,000
```

After dropping that interval:

```text
Remaining counted Good:
  9,800 - 1,850 = 7,950

Remaining counted Bad:
  200 - 150 = 50

Remaining counted Total:
  10,000 - 2,000 = 8,000

SLI after correction:
  7,950 / 8,000 × 100 = 99.375%
```

Do not calculate `(9,800 + 150) / 10,000`. Corrections in this example do not convert 150 Bad into Good.

### 6.2. Absolute Budget Must Also Be Recalculated

With an illustrative 99% target:

```text
Before correction:
  N = 10,000
  budget = 10,000 × 1% = 100 Bad
  actual 200 Bad
  200% budget used.

After correction:
  N = 8,000
  budget = 8,000 × 1% = 80 Bad
  50 Bad remaining
  62.5% budget used.
```

Both ratio and budget change because the counted event set changed. Do not keep the 100-event budget when the denominator shrank to 8,000.

### 6.3. Dropping a Good Interval Can Lower the Ratio

Independent example:

```text
Initial:
  Good = 990
  Bad = 10
  N = 1,000
  SLI = 99%.

Correction contains only 400 Good, zero Bad.

After correction:
  Good = 590
  Bad = 10
  N = 600
  SLI ≈ 98.3333%.
```

The post-correction result is lower because the same ten Bad events sit in a smaller denominator.

This shows corrections do not guarantee raising an SLO. Pick intervals by policy and evidence, rather than widening the window until the desired number appears.

### 6.4. If All Data in the Window Is Dropped

If a correction covers every event being counted, the denominator may have zero events left. In that case, do not assign 100% or report zero impact.

Note clearly:

```text
No eligible events remain in the counted set after adjustment.
Inspect actual tool status and display.
This limitation must accompany the report conclusion.
```

## 7. Calculating Corrections for Monitor-Based and Time Slice SLOs

### 7.1. Monitor-Based Excludes Time from the Denominator

Consider 60 fully classified minutes:

```text
50 good minutes.
10 bad minutes.
Initial SLI = 50/60 × 100 ≈ 83.3333%.
```

A 20-minute correction contains 12 good minutes and 8 bad minutes:

```text
Remaining counted Total:
  60 - 20 = 40 minutes.

Remaining counted Good:
  50 - 12 = 38 minutes.

Remaining counted Bad:
  10 - 8 = 2 minutes.

SLI after correction:
  38/40 × 100 = 95%.
```

With a 99% target in this exercise:

```text
Initial budget:
  60 × 1% = 0.6 minutes.

Budget after correction:
  40 × 1% = 0.4 minutes.
```

Short intervals here are for manual math, not declaring a one-hour target in Datadog.

### 7.2. Time Slice Counts the Correction Interval as Uptime

For Time Slice, corrections count as uptime and total time stays unchanged. [Datadog Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/).

Using an example with the same time split, assuming boundaries align with slice edges:

```text
Initial:
  50 good minutes, 10 bad minutes out of 60 minutes.

20-minute correction:
  12 originally good minutes remain good.
  8 originally bad minutes are counted as uptime.

After correction:
  Good = 50 + 8 = 58 minutes.
  Bad = 10 - 8 = 2 minutes.
  Total = 60 minutes.

SLI = 58/60 × 100 ≈ 96.6667%.
```

The result differs from monitor-based's 95% because the denominator is treated differently. Do not use these two figures to claim one type is "more accurate" before deciding which quality model to measure.

### 7.3. Checking Boundaries and Overlaps

When calculating manually, use one single timeline. If two corrections overlap, do not subtract the intersection twice in a reconciliation table.

Example:

```text
Interval A: [22:00, 22:20)
Interval B: [22:10, 22:30)

Union of time:
  [22:00, 22:30) = 30 minutes,
  not 40 minutes.
```

This is how to prepare a time-check table. When multiple corrections exist, inspect which objects apply and compare with tool results rather than mechanically summing object durations.

### 7.4. Calendar Time and Counted Time Can Differ

An SLO labeled 30 days can have fewer than 30 days in the denominator of a time-excluding model if corrections or exclusion rules apply.

Conversely, Time Slice keeps total time intact and counts corrections as uptime. Reports must state the SLO type so readers understand budget units and denominators.

## 8. Selecting Correction Scope by SLO

### 8.1. Selecting One SLO or a Set of SLOs by Tags

Datadog lets you select one SLO by name or a set of SLOs via a tag query. Tag-based corrections are evaluated at SLO calculation time, so new SLOs or SLOs whose tags change to match may also be affected. [Datadog SLO Status Corrections](https://docs.datadoghq.com/service_level_objectives/#tag-based-corrections).

Selection examples:

```text
Single SLO:
  Checkout gateway success — prod.

By tags:
  env:prod service:checkout-api
```

Before selecting tags, list intended SLOs and SLOs that must remain unaffected.

| Illustrative SLO | Expectation |
| --- | --- |
| Checkout success / prod | Review per record |
| Checkout latency / prod | Review separately whether same policy applies |
| Checkout success / staging | Outside production scope |
| Payment success / prod | Outside Checkout work |
| Global Checkout | Must check if broader than maintenance region |

Identical tags do not prove every SLO shares the same adjustment rationale. A latency SLO and a data-correctness SLO may need different interpretations during the same change.

### 8.2. Tag Queries Select SLO Objects, Not Requests

A query like:

```text
env:prod service:checkout-api
```

matches tags attached to SLO objects. It is not a filter directly over logs, traces, or requests.

Do not copy a downtime's group scope and assume the correction filters that exact event group. Check the underlying query and scope of each selected SLO.

### 8.3. Changing Tags Can Affect Calculations Upon Review

Because tag-based scope evaluates when calculating SLOs, changing tags after creating a correction can alter which SLOs are impacted.

In operational management:

```text
When changing an SLO's tags:
  check related tag-based corrections.

When creating a new SLO:
  check whether it matches recurring or historical corrections.

When comparing reports:
  record scope and active corrections at reconciliation time.
```

Avoid overly broad management tags as a shortcut when the adjustment is actually meant for a single object.

### 8.4. Do Not Assume Every Attribute Can Be Changed After Creation

Datadog does not allow changing scope or converting a correction between one-time and recurring after creation. [Datadog SLO Status Corrections](https://docs.datadoghq.com/service_level_objectives/#access-in-the-ui).

Therefore, verify type and scope before saving. If the initial design was wrong, keep a change record and use proper lifecycle management on that object instead of stacking overlapping corrections to compensate in hard-to-audit ways.

## 9. Scheduling and Creating Corrections from a Prepared Record

### 9.1. Prepare Input Data

```text
Correction intent:
  handle the Checkout DB upgrade window separately per agreed policy.

Target:
  SLO ID or previewed tag-matched SLO set.

Window:
  22:00–22:30 Asia/Ho_Chi_Minh.

Category:
  Scheduled Maintenance.

Description:
  CHG-DEMO-073, owner, reason, and evidence link.

Verification:
  compare numerators/denominators or time before and after.
```

This is an operator record, not an API schema.

### 9.2. Reason Categories and Schedules

The correction API provides categories `Scheduled Maintenance`, `Outside Business Hours`, `Deployment`, and `Other`. Recurring schedules use `start`, `duration`, and `rrule`; supported rules include FREQ, INTERVAL, COUNT, UNTIL, and BYDAY. [Create an SLO correction](https://docs.datadoghq.com/api/latest/service-level-objective-corrections/create-an-slo-correction/).

An outside-business-hours window is only valid if the agreed quality scope genuinely excludes that time. Services still serving overnight customers must be interpreted against actual obligations and demand.

For recurring schedules, check every occurrence, timezone, and review date. Do not leave a test exemption running indefinitely without an owner.

### 9.3. Creating via the UI

Open **SLOs → Corrections → New Correction**, or **Correct status** inside SLO details. Choose scope, category, schedule, and notes, then Apply. [Datadog SLO Status Corrections](https://docs.datadoghq.com/service_level_objectives/#access-in-the-ui).

When practicing in an authorized environment:

1. Cross-check selected SLOs against the record.
2. Verify start time, end time, and timezone.
3. For recurring schedules, inspect upcoming occurrences.
4. Write a description clear enough to identify owner and reason.
5. Review everything before applying.
6. Save the correction ID to verify the right object afterward.

Practice can stop at preparing the record if suitable data sources or environments are unavailable.

### 9.4. Corrections Suggested from Downtime Still Need Review

When creating a new downtime by monitor tags and SLOs share those tags, the editor may suggest **Preview SLO Correction**. Operators must still review scope and apply it; not every downtime automatically excludes from SLOs. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

If the downtime only mutes one group while the SLO covers multiple groups, pay special attention to scope. Two operations may share a schedule without sharing the same data population.

### 9.5. One-Time API Payload to Read Structure

The example below uses a placeholder SLO ID. Timestamps correspond to 22:00–22:30 Vietnam time on 2027-01-17:

```json
{
  "data": {
    "type": "correction",
    "attributes": {
      "category": "Scheduled Maintenance",
      "description": "CHG-DEMO-073: Checkout DB maintenance; owner Checkout.",
      "slo_id": "<SLO_ID>",
      "start": 1800198000,
      "end": 1800199800,
      "timezone": "Asia/Ho_Chi_Minh"
    }
  }
}
```

The API uses epoch **seconds** for start/end, and requires exactly one of `slo_id` or `slo_query`. Creating corrections requires the `slos_corrections` permission. [Create an SLO correction](https://docs.datadoghq.com/api/latest/service-level-objective-corrections/create-an-slo-correction/).

If selecting by tags, replace the identifier with an example like:

```json
{
  "slo_query": "env:prod service:checkout-api"
}
```

Do not include both selectors in the same request. `timezone` controls time display; epoch remains an absolute point in time. Do not confuse seconds with milliseconds.

This lesson presents the payload to learn structure, not to send real API requests.

## 10. Reconciling Results After a Correction

### 10.1. Use the Same Window Before and After

A verification table should contain:

| Quantity | Before | After |
| --- | --- | --- |
| SLO ID and type | Record | Must be the intended object |
| Observation span | Same boundaries | Same boundaries |
| Good/Bad or time | Record counts | Compare affected portion |
| Counted total | Record denominator | Verify per SLO type |
| Target | Record level | Confirm unchanged in comparison |
| Corrections | None or prior list | Actually applied list |

If a rolling window shifts between snapshots, events entering/leaving the window can also change results. Pin a fixed comparison range when the tool allows and note the observation timestamp.

### 10.2. Display Toggle Is Not Removing a Correction

The correction toggle in SLO details only controls Performance charts/data; overall status and error budget still account for corrections. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#visualizing-status-corrections).

Thus, turning off display to view raw impact does not mean the correction was deleted or alerts switched to unadjusted calculations.

When sharing screenshots with others, note the display toggle state and the list of relevant corrections.

### 10.3. Preserve Both Real Impact and Policy-Based Calculation

Report template:

```text
Actual event:
  Checkout had errors during database cutover.

Data:
  record timestamps and verified coverage level.

Notifications:
  which downtime was used, scope, and timestamps.

SLO adjustment:
  correction ID, target SLO, category, and window.

Result:
  adjusted indicator alongside affected data portion.

Limitations:
  which intervals lack evidence or await measurement restoration.
```

Such reporting helps readers understand both the quality that occurred and the calculation rules applied.

### 10.4. Maintain Change Audit Trails

Datadog emits audit events when creating, editing, or deleting SLOs/corrections, viewable via Event Explorer or Audit History. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#slo-and-slo-status-correction-audit-events).

Alongside system trails, operational records should link to changes, incidents, or telemetry repair tasks. A description saying only "fix SLO" fails to explain why an adjustment occurred.

The API supports reading, updating, and deleting corrections for lifecycle management. [Datadog SLO Corrections API](https://docs.datadoghq.com/api/latest/service-level-objective-corrections/). When fixing an error, target the exact ID and re-verify results instead of stacking a wider new correction on top to compensate.

## 11. Investigating Unexpected Results

### 11.1. Muted Yet the SLO Still Drops

Check:

```text
Is the SLO monitor-based?
Did the monitor still enter ALERT?
Was any correction actually applied?
Did the correction target the right SLO and right time?
```

If only a downtime existed, the SLO can still reflect error duration. That is a difference in purpose, not automatically a misconfiguration.

### 11.2. No Data Yet the SLO Still Passes

Check:

- SLO type.
- Monitor missing-data setting, if any.
- Actual traffic and reference sources.
- Query scope after tag changes.
- Intervals excluded or counted as uptime.

Conclusions should state certainty clearly. "Insufficient data to confirm quality" is more useful than sending a high percentage alone.

### 11.3. Correction Lowered the SLO

Check whether the corrected interval contained mostly good events or good time. For metric-based and monitor-based SLOs, shrinking the denominator can make remaining bad portions carry greater weight.

Verify with counts or a timeline table as in earlier examples. Do not tweak timestamps merely to flip the result direction.

### 11.4. An Unintended SLO Was Also Adjusted

Inspect tag-based corrections:

```text
Which tags did the SLO have at calculation time?
Which key/values did the correction query select?
Was a new SLO created or were tags edited after creation?
Does the SLO cover a broader scope than the work?
```

If fixing is needed, record the cause and proper scope. Avoid editing management tags casually to dodge a correction without checking other configs relying on those tags.

### 11.5. Two People See Different Numbers

Reconcile in order:

1. Same SLO ID and SLO type?
2. Same window and end timestamp?
3. Same group or display filter?
4. Same correction display toggle in Performance?
5. Did correction lists or new data change between views?

These questions separate viewing differences from calculation errors.

## 12. Practice Exercise: From Missing Data to Reporting Decisions

### 12.1. Scenario

Suppose Checkout has a planned upgrade:

```text
22:00–22:30: maintenance window.
22:05–22:20: connection errors observed.
22:10–22:15: a metric source interrupted.
Downtime muted only the Checkout monitor in one region.
There is a global success SLO and a regional latency SLO.
```

The first task is not creating a correction. List the missing information:

- Which events were sufficiently observed?
- Is there another source confirming 22:10–22:15?
- Which interval does quality policy permit handling separately?
- Is a global SLO appropriate to adjust for single-region maintenance?
- Who confirms actual scope and timestamps?

### 12.2. Establish Three Decision Tracks

```text
Observation:
  fix the metric source and note incomplete coverage.

Notifications:
  confirm downtime covers the right monitor/group,
  keep signals outside maintenance scope active.

SLO:
  apply correction only to justified SLOs and windows;
  record calculation per SLO type.
```

The three tracks may have different owners. Whoever creates a downtime does not automatically decide every exemption in quality reporting.

### 12.3. Numerical Calculation Practice

Use the metric-based data from Section 6:

```text
Full window: 9,800 Good, 200 Bad.
Correction interval: 1,850 Good, 150 Bad.
```

Recalculate:

- Remaining counted Good and Bad.
- Remaining denominator.
- Before/after SLI.
- Before/after budget at a 99% target.

Then use the 60-minute example from Section 7 to explain why monitor-based and Time Slice yield different results.

### 12.4. Scope-Checking Practice

Build a table containing:

```text
SLO by name or ID.
SLO tags.
Data scope the SLO inherently measures.
Proposed correction to apply.
Reason that SLO does or does not need adjustment.
```

Add a hypothetical new SLO sharing the same tags. Explain why tag-based corrections must be treated as a managed scope rule, not just a static list fixed on creation day.

### 12.5. Evidence of Completion

A clear exercise output contains:

- Diagnosis of the missing-data interval and observation limits.
- Maintenance record with time, timezone, and owner.
- Downtime scope kept independent from correction scope.
- Accurate calculation for the selected SLO type.
- Target SLO, hypothetical correction ID, and rationale.
- Before/after reconciliation method along with change audit trail.

## 13. Common Misconceptions

| Misconception | Correct Interpretation |
| --- | --- |
| No metrics means the service has no errors | Must check traffic and collection pipeline |
| NO DATA always counts as bad | Depends on SLO type and source monitor |
| Muting auto-excludes maintenance from SLOs | Muting affects notifications; correction is a separate decision |
| Corrections recreate lost data | They alter calculation, not reconstruct telemetry |
| Metric-based correction turns Bad into Good | It drops both Good and Bad inside the interval |
| Monitor-based correction keeps denominator unchanged | That time interval is excluded from calculation |
| Time Slice handles corrections like monitor-based | Time Slice counts that interval as uptime |
| Corrections always make percentages go up | Dropping a good interval can lower the remaining ratio |
| Downtime and SLO tags guarantee identical scope | Must inspect each configuration's target objects and data |
| Turning off toggle removes correction from overall | Performance toggle does not remove overall/budget impact |
| Once a recurring schedule is created, no review is needed | Owner, scope, and rationale must stay valid |
| Green post-adjustment SLO means zero impact | Reports must keep real impact alongside calculation rules |

A clear process always preserves three facts: **what was observed, which notifications were paused, and what calculation adjustment was made**. When those three layers carry separate evidence and scopes, SLOs continue supporting operational decisions even during maintenance or telemetry interruptions.
