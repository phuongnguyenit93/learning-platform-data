# Calculate Metrics from a Timeline and Evaluate Data Limitations

## Learning Objectives

After this exercise, learners will be able to:

- Construct an incident timeline from multiple sources and distinguish event time, observation time, ingestion time, and decision time.
- Identify impact start, first signal, actionable alert, page delivery, acknowledgement, incident declaration, mitigation start/completion, service restoration, verified recovery, and closure.
- Compute duration metrics such as time to detect, time to notify, time to acknowledge, time to declare, time to mitigate, time to restore, time to verified recovery, and incident lifecycle duration.
- Distinguish single-incident metrics from multi-incident averages like MTTD, MTTA, and MTTR.
- Calculate SLIs, error ratios, error budget consumption, and burn rates from event-based data.
- Align an incident timeline with an SLI timeline without attributing all errors in a window to one incident without evidence.
- Evaluate clock skew, time zones, event-to-ingestion delay, sampling, missing data, duplicate events, and denominators.
- Represent timestamp uncertainty and avoid false precision.
- Choose median, percentiles, mean, or distributions suited to the operational question.
- Separate service impact duration, response duration, mitigation duration, recovery verification, and administrative closure.
- Analyze cohorts, severity, workload, seasonality, and overlapping incidents to avoid flawed comparisons.
- Write a metrics report stating definitions, formulas, data sources, limitations, and confidence levels.
- Propose telemetry and timeline-capture improvements so future investigations rely on cleaner data.

This lesson belongs to the **Hands-on Exercises** chapter of module **DEVOPS_INCIDENT_MANAGEMENT**. The module builds service incident management capabilities from **detection, impact triage, and Incident Command through investigation, mitigation, and recovery verification**, while practicing **emergency communications, blameless postmortems, runbook improvements, and response drills**. This exercise uses a single fictional incident dataset throughout to calculate metrics and test which conclusions the data supports or does not yet support.

> **Principle:** Every time metric must specify start point, end point, source, time zone, and missing-data handling rules. Every ratio must specify numerator, denominator, and scope. An arithmetically exact figure can still be operationally wrong if timestamps, denominators, or attribution are untrustworthy.

## 1. Why Calculate Metrics from a Timeline?

Timelines answer questions a single status update cannot capture:

- When did users first experience impact?
- When did the first signal appear?
- When was the alert generated, delivered, and acknowledged?
- When was an Incident Commander appointed?
- When was mitigation decided and execution started?
- When did symptoms drop, and when did critical journeys work again?
- When were data reconciled and recovery verified?
- How long after recovery did the incident close?
- Which facts were only discovered post-incident?

Duration metrics expose bottlenecks across detection, paging, coordination, decision-making, mitigation, and recovery. However, numbers alone never explain root causes. For example, a long time to acknowledge might stem from broken paging routes, overloaded shifts, vague alerts, or responders already handling another incident. Always cross-check figures against evidence and context.

## 2. Distinguishing Event Timeline from Incident Lifecycle

The event timeline records observed occurrences chronologically. The incident lifecycle tracks management and coordination states. They relate closely, yet are not identical.

A service may begin degrading before an incident is declared. SLIs may return to baseline before data reconciliation finishes. An incident may remain open after user impact ends to monitor stability or complete handoffs.

Track milestones separately:

- Impact begins.
- First symptom observed.
- First actionable signal.
- Alert fired.
- Page delivered.
- Responder acknowledged.
- Incident declared.
- Mitigation decided.
- Mitigation started/completed.
- User-facing service restored.
- Recovery verified.
- Incident closed.

Never use the incident declaration timestamp as impact start when evidence shows users were affected earlier.

## 3. Glossary of Timeline Anchors

| Anchor | Definition | Common Sources |
| --- | --- | --- |
| Impact start | Moment users/service stopped meeting criteria | Synthetics, request logs, customer telemetry |
| First symptom | First observable sign of trouble | Probes, metrics, logs, traces |
| First actionable signal | Signal clear enough to trigger investigation/response | Alert rules or monitors |
| Alert fired | Timestamp rule triggered alert | Alert manager |
| Page delivered | Timestamp notification reached responder | Paging provider |
| Acknowledged | Responder confirmed ownership receipt | Paging ACK |
| Incident declared | Incident formally opened per process | Incident tool / bridge |
| Mitigation decided | Remediation path approved | Decision log |
| Mitigation started | Mitigation execution began | Change / command / feature flag |
| Mitigation completed | Execution finished and effective state confirmed | Deployment / controller / audit |
| Service restored | User-facing SLIs returned to defined targets | SLIs / synthetics / business probes |
| Recovery verified | Recovery, data, and stability gates confirmed | IC / service / data authorities |
| Incident closed | Incident lifecycle finalized | Incident management system |

One anchor may have multiple sources. Define the source of truth or precedence rule before calculating.

## 4. Time Metrics to Distinguish

| Metric | Formula | Meaning |
| --- | --- | --- |
| Time to first signal | First symptom/signal − impact start | Time until first observable sign |
| Time to actionable alert | Alert fired − impact start | Time until actionable alert triggers |
| Alert delivery latency | Page delivered − alert fired | Paging platform delivery delay |
| Time to acknowledge | ACK − page delivered | Responder acknowledgement time |
| Impact-to-ACK | ACK − impact start | Total time from impact to responder ACK |
| Time to declare | Incident declared − impact start | Time until incident formally opened |
| Decision latency | Mitigation decision − decision question raised | Time to reach decision |
| Time to mitigation start | Mitigation started − impact start | Time until remediation starts |
| Time to mitigation complete | Mitigation completed − impact start | Time until mitigation finishes |
| Time to service restoration | Service restored − impact start | Time until user-facing service meets criteria |
| Time to verified recovery | Recovery verified − impact start | Time until recovery is fully validated |
| Incident lifecycle duration | Incident closed − incident declared | Time incident was actively managed until closure |
| Impact duration | Impact end − impact start | Duration users were impacted per definition |

Metric names vary by organization. What matters is unambiguous definitions applied consistently.

## 5. MTTD, MTTA, and MTTR Have No Single Universal Definition

Common acronyms are used inconsistently across the industry:

- **MTTD:** Mean Time to Detect; some measure from impact start to alert, others to human awareness.
- **MTTA:** Mean Time to Acknowledge; some measure from alert fired, others from page delivered.
- **MTTR:** can mean Mean Time to Repair, Restore, Recover, or Resolve.
- **MTTM:** sometimes used for Mean Time to Mitigate.

In reports, never write just `MTTR`. Write explicitly:
- Mean time to mitigation completion.
- Mean time to service restoration.
- Mean time to verified recovery.
- Mean time to incident closure.

For a single incident, refer to its duration or latency (e.g., TTD = 3 minutes). Use `mean` only when averaging across a defined set of incidents.

## 6. Calculating Durations

Normalize all timestamps to the same time zone and rounding rules before subtracting.

\[
Duration = End\ timestamp - Start\ timestamp
\]

Conventions:

- Store timestamps in UTC.
- Display local time only for readability and label the time zone explicitly.
- Compute durations using standard timestamps or monotonic clocks when available.
- Never compute from pre-rounded display strings.
- If an anchor is an estimate, preserve its uncertainty.
- If an anchor is missing, record `unknown`/`censored` rather than fabricating values.
- If end time has not occurred yet, label `ongoing` alongside elapsed duration so far.

Never substitute ticket creation time for impact start if the ticket opened later. Never substitute bridge closure time for verified recovery.

## 7. Practice Dataset: Fictional Incident

A checkout API has a 99.9% availability SLO over a rolling 30-day window. After a deployment, Region A experiences elevated checkout errors. Region B shows no signs of impact. The team rolls back the application; afterward, the Data team reconciles transactions before confirming recovery.

Use the following fictional dataset consistently across all calculations:

| ID | Time UTC | Event | Source |
| --- | --- | --- | --- |
| E01 | 08:52:00 | Deployment started | CI/CD |
| E02 | 08:57:00 | Deployment completed | Deployment controller |
| E03 | 09:00:00 | Estimated impact start | Synthesized user-facing evidence |
| E04 | 09:00:12 | External synthetic failed first time | Synthetic monitor |
| E05 | 09:03:00 | Alert rule breached threshold and fired | Alert manager |
| E06 | 09:06:00 | Page delivered to primary on-call | Paging provider |
| E07 | 09:08:00 | Primary on-call ACK | Paging provider |
| E08 | 09:12:00 | Incident declared; IC assigned | Incident system |
| E09 | 09:15:00 | Deployment logged as hypothesis to test | Incident timeline |
| E10 | 09:20:00 | Rollback decision approved | Decision/change log |
| E11 | 09:23:00 | Rollback started | Deployment controller |
| E12 | 09:31:00 | Rollback completed | Deployment controller |
| E13 | 09:35:00 | Aggregate SLI returned to baseline | SLI pipeline |
| E14 | 09:42:00 | Business synthetic began passing consecutively | Business probe |
| E15 | 10:05:00 | Data reconciliation completed | Data validation record |
| E16 | 10:10:00 | Recovery verified | IC/service/data authority |
| E17 | 10:20:00 | Incident closed | Incident system |

`E03` is an estimate derived from user-facing data, not an exact timestamp. `E04` is the first signal captured by the synthetic monitor. `E09` merely records a hypothesis involving the deployment; it does not prove the deployment caused the incident.

## 8. Calculate Time to First Signal and Time to Actionable Alert

From the dataset:

- Estimated impact start: 09:00:00.
- First synthetic failure: 09:00:12.
- Alert fired: 09:03:00.

Calculations:

- Impact to first synthetic signal: 12 seconds.
- Impact to actionable alert: 3 minutes.
- First signal to actionable alert: 2 minutes 48 seconds.

State definitions explicitly. If the organization defines detection at `alert fired`, TTD is 3 minutes. If defined at first externally observed symptom, it is 12 seconds. Both figures can be valid for different questions.

## 9. Calculate Alert Delivery and Acknowledgement Latency

From the timeline:

- Alert fired: 09:03.
- Page delivered: 09:06.
- ACK: 09:08.

Results:

- Alert delivery latency = 3 minutes.
- Time to acknowledge measured from page delivery = 2 minutes.
- Impact-to-ACK = 8 minutes.

Never measure ACK from `alert fired` without saying so, as that yields 5 minutes. Reports should separate paging delivery delays from responder response time.

## 10. Calculate Time to Incident Declaration

- ACK: 09:08.
- Incident declared: 09:12.
- Impact start: 09:00.

Results:

- ACK to incident declaration = 4 minutes.
- Impact to incident declaration = 12 minutes.

Those four minutes may cover verifying impact, finding the service owner, triaging severity, paging an IC, and opening a bridge. Do not label this a delay without knowing the workflow, available info, and context at the time.

## 11. Calculate Decision Latency

In the dataset:

- Incident declared: 09:12.
- Mitigation decision recorded: 09:20.
- Rollback started: 09:23.

If the rollback decision question was raised at 09:12, decision latency is 8 minutes. However, `incident declared` is not necessarily when the rollback question arose. True decision latency requires logging a `decision question raised` event.

With current data, you can report `declaration to decision = 8 minutes`, while refraining from calling it pure decision time without the question timestamp.

## 12. Calculate Time to Mitigation

- Impact start: 09:00.
- Rollback started: 09:23.
- Rollback completed: 09:31.

Results:

- Time to mitigation start = 23 minutes.
- Rollback execution duration = 8 minutes.
- Time to mitigation completion = 31 minutes.

Mitigation start and completion are separate anchors. An action may start early without reducing impact yet, or reduce impact gradually across cohorts. When mitigation rolls out in stages, record each stage rather than just the final timestamp.

## 13. Calculate Time to Service Restoration

The aggregate SLI returned to baseline at 09:35.

From impact start 09:00 to SLI baseline is 35 minutes. Yet this reflects aggregate SLI restoration only. Business synthetics began passing consistently at 09:42—seven minutes later.

When specific user journeys matter more than aggregate metrics, never treat 09:35 as final recovery time. Report both timestamps and their definitions.

## 14. Calculate Time to Verified Recovery

Recovery was verified at 10:10.

- Impact start to recovery verified = 70 minutes.
- Rollback completion to recovery verified = 39 minutes.
- SLI baseline to recovery verified = 35 minutes.
- Business synthetic start-passing to recovery verified = 28 minutes.

During those 28 minutes, the team monitored business synthetic stability, finished data reconciliation at 10:05, and obtained recovery sign-off at 10:10. If policy requires a longer stability window, verified recovery shifts accordingly.

## 15. Calculate Impact Duration and Incident Lifecycle Duration

If impact end is defined as verified recovery at 10:10:

- Impact duration = 70 minutes.
- Incident lifecycle duration = 10:20 − 09:12 = 68 minutes.
- Impact start to incident closure = 80 minutes.
- Recovery verified to incident closure = 10 minutes.

Incident lifecycle duration is shorter than impact-to-close here because the incident was declared after impact started. Never substitute incident lifecycle duration for user impact duration.

## 16. Summary Table of Time Metrics

| Metric | Result | Notes |
| --- | ---: | --- |
| Impact → first synthetic signal | 12 seconds | First observable symptom |
| Impact → actionable alert | 3 minutes | Using alert fired as detection point |
| Alert fired → page delivered | 3 minutes | Paging delivery |
| Page delivered → ACK | 2 minutes | Responder acknowledgement |
| Impact → ACK | 8 minutes | Total to responder ACK |
| ACK → incident declared | 4 minutes | Not equivalent to decision latency |
| Impact → incident declared | 12 minutes | Lifecycle declaration |
| Impact → rollback start | 23 minutes | Mitigation started |
| Rollback execution | 8 minutes | 09:23–09:31 |
| Impact → mitigation complete | 31 minutes | Rollback completed |
| Impact → aggregate SLI baseline | 35 minutes | Aggregate restoration |
| Impact → recovery verified | 70 minutes | Includes business/data validation |
| Incident declared → closed | 68 minutes | Lifecycle duration |
| Impact → incident closed | 80 minutes | Includes 12 minutes pre-declaration |

These numbers represent durations for a single fictional incident. Never call them service-wide MTTD/MTTA/MTTR.

## 17. SLIs by Time Bucket

Across the same 70-minute window from 09:00 to 10:10, request-based data shows:

| Window UTC | Eligible Requests | Bad Events | Error Ratio |
| --- | ---: | ---: | ---: |
| 09:00–09:10 | 10,000 | 1,000 | 10.0% |
| 09:10–09:20 | 10,000 | 900 | 9.0% |
| 09:20–09:30 | 10,000 | 800 | 8.0% |
| 09:30–09:40 | 10,000 | 300 | 3.0% |
| 09:40–09:50 | 10,000 | 10 | 0.1% |
| 09:50–10:00 | 10,000 | 10 | 0.1% |
| 10:00–10:10 | 10,000 | 10 | 0.1% |
| **Total** | **70,000** | **3,030** | **4.3286%** |

Bucket 09:30–09:40 spans rollback completion at 09:31 and SLI recovery at 09:35. Consequently, the bucket's overall error ratio remains elevated even though the tail end recovered.

## 18. Calculate SLI and Error Ratio for the Full Window

Total eligible requests = 70,000.

Total bad events = 3,030.

Good events = 70,000 − 3,030 = 66,970.

\[
SLI = \frac{66,970}{70,000} \approx 0.956714
\]

SLI is approximately 95.6714%.

\[
Error\ ratio = \frac{3,030}{70,000} \approx 0.043286
\]

Error ratio is approximately 4.3286%.

Never average the seven bucket error ratios when denominators vary across buckets. Here each bucket happens to have 10,000 eligible requests so the unweighted mean coincides with the pooled ratio; with varying denominators, always divide total bad events by total eligible events.

## 19. Calculate Error Budget from SLO

Availability SLO = 99.9%.

\[
Allowed\ error\ ratio = 1 - 0.999 = 0.001
\]

Allowed error ratio is 0.1%.

Assume 30 days contain 43,200,000 eligible requests:

\[
Error\ budget = 43,200,000 \times 0.001 = 43,200
\]

The window's error budget is 43,200 bad events.

The incident window recorded 3,030 bad events. Counting all observed bad events:

\[
Budget\ consumed = \frac{3,030}{43,200} \times 100 \approx 7.0139\%
\]

The incident window corresponds to roughly 7.01% of the 30-day error budget under these assumptions.

## 20. Calculate Burn Rate

Error ratio during incident window = 4.3286%.

Allowed error ratio = 0.1%.

\[
Burn\ rate = \frac{0.043286}{0.001} \approx 43.29
\]

Pooled burn rate across the 70-minute window is roughly 43.29x, meaning the observed error ratio was about 43.29 times the allowed error rate.

This does not mean the service burned 43 times its entire monthly budget. Total budget consumed is computed separately from bad event count vs. total budget.

## 21. Reconcile Burn Rate Against Observation Duration

30 days equal 43,200 minutes. The incident window spans 70 minutes.

Assuming an average traffic rate of 1,000 requests/minute across the entire SLO window, budget consumption cross-checks as:

\[
43.29 \times \frac{70}{43,200} \approx 0.0701
\]

Or roughly 7.01% of budget, matching 3,030 / 43,200.

This cross-check aligns solely because the example assumes 43.2 million eligible requests over 30 days (1,000 req/min average). If traffic during an incident window differs sharply from the monthly average, multiplying burn rate by time fraction will not match actual event-budget consumption. Always rely on actual counts and the SLO denominator.

## 22. Baseline and Attribution

Assume a pre-incident baseline error ratio of 0.1%. Across 70,000 eligible requests, expected baseline bad events are:

\[
70,000 \times 0.001 = 70
\]

A simple estimate of excess bad events above baseline is:

\[
3,030 - 70 = 2,960
\]

You can report:

- Actual bad events in window: 3,030.
- Expected baseline bad events: ~70.
- Estimated excess bad events: ~2,960.
- Actual budget consumption: ~7.01%.
- Estimated excess budget consumption: ~6.85%.

Do not automatically treat all 2,960 events as incident-attributable. Verify whether the baseline is representative, cohort error distribution, incident causality, background noise, and overlapping changes. Official SLOs still count all bad events per published definitions; baseline subtraction is purely supplementary attribution analysis.

## 23. Why Causation Cannot Be Inferred from Timeline Alone

Deployment finished at 08:57, impact started around 09:00, and errors dropped after rollback. That sequence is notable, yet insufficient to prove the deployment caused the incident.

Check:

- Did dependencies or traffic change at the same time?
- Did rollback revert an accompanying config or feature flag?
- Did other regions running the same revision remain healthy?
- Do traces or logs link errors to the new code path?
- Can the fault be reproduced using that artifact/config?
- Were there side effects or delayed recovery?

Timelines generate hypotheses and locate decision points; causal findings require further evidence.

## 24. Event Time, Observation Time, and Ingestion Time

An event can carry multiple timestamps:

- **Event time:** when the event occurred per the source clock.
- **Observation time:** when monitors/responders saw it.
- **Ingestion time:** when data reached the storage pipeline.
- **Processing time:** when the system evaluated the event.
- **Decision time:** when an authorized person made a decision.
- **Recording time:** when the event was logged in a ticket/timeline.

For example, a synthetic failure occurs at event time 09:00:12, hits the collector at 09:00:18, and renders on dashboards at 09:00:25. Using ingestion time instead of event time artificially inflates detection latency. Keep these fields separate whenever sources expose them.

## 25. Clock Skew and Time Zones

Systems can suffer clock drift. In an extended example:

- An application node runs ~40 seconds fast relative to UTC.
- A database host runs ~25 seconds slow relative to UTC.
- The paging provider is synced to UTC.
- The incident scribe entered local timestamps without specifying the time zone.

When comparing closely spaced events, drift can invert event order or yield negative durations. Always:

- Record time zone and source.
- Monitor NTP/clock offsets.
- Preserve raw timestamps alongside normalized timestamps.
- Document offsets and uncertainty when correcting.
- Use monotonic clocks for internal durations where available.
- Never manually rewrite history without an audit trail.

## 26. Evaluating Uncertainty at Impact Start and Recovery End

Suppose:

- Estimated impact start: 09:00:00 ± 30 seconds.
- Estimated verified recovery: 10:10:00 ± 15 seconds.

Central duration is 70 minutes.

Lower bound:

- Earliest end: 10:09:45.
- Latest start: 09:00:30.
- Minimum duration = 69 minutes 15 seconds.

Upper bound:

- Latest end: 10:10:15.
- Earliest start: 08:59:30.
- Maximum duration = 70 minutes 45 seconds.

Report the range `69m15s–70m45s`, with a central estimate of 70 minutes. Never claim an exact `70m00s` when both endpoints carry uncertainty.

## 27. Missing Timestamps and Censored Observations

Some events lack timestamps:

- Exact impact start is unknown.
- Alert fired, yet provider did not store delivery time.
- Responder ACKed verbally with no system event.
- Recovery has not been confirmed when the report runs.
- Incident remains open.

Never interpolate a missing value into a seemingly exact timestamp. Record:

- `Unknown`: insufficient evidence.
- `Estimated`: derived from other sources, with a range.
- `Right-censored`: end event has not yet occurred at measurement time.
- `Left-censored`: event began before observation started.
- `Partial`: only part of the window is known.

While an incident is ongoing, time-to-recovery is not a finished number; it is at least the elapsed time so far.

## 28. Late-Arriving Data and Duplicate Events

Observability pipelines can ingest late. Alerts may generate on event time yet reach dashboards afterward. Retries or replays can create duplicate records.

Check:

- Is event ID unique?
- Is there ingestion delay?
- Were events replayed?
- Did aggregation windows close before late data arrived?
- Were there late corrections or backfills?
- Do dashboards rewrite historical buckets?
- Which snapshot did the final report freeze?

Deduplicate by event ID or appropriate keys—never blindly drop two events sharing a timestamp. If unique IDs are absent, document the rule and uncertainty.

## 29. Sampling and Observability Limits

Logs/traces may be sampled. Metrics may be downsampled. Synthetic probes test only a single path.

Sampling affects:

- Detection of rare errors.
- Error rates in small cohorts.
- Tail latency.
- Cross-service correlation.
- Estimates of true event counts.

Document sampling rates, adaptive sampling rules, and missing spans. Never extrapolate a whole population from an unrepresentative sample. For critical transactions, rely on authoritative counters or business ledgers where appropriate.

## 30. Shifting Denominators and Eligible Events

Ratios are meaningful only when denominators are sound. Denominators break when:

- Requests drop upstream of the measurement point.
- Retries count as multiple events.
- Health probes count as user traffic.
- One region stops shipping metrics.
- Label cardinality causes series drops.
- Filters or exclusions change.
- Traffic shifts across regions mid-incident.
- Queue ACKs are counted as workflow successes.

Document eligible-event definitions, numerator/denominator sources, and versions. Never display a ratio when the denominator is unreliable; show raw counts and data-quality status instead.

## 31. Aggregation Windows Can Mask Transitions

10-minute buckets smooth noise yet obscure exact mitigation timing. Here, bucket 09:30–09:40 shows a 3% error ratio even though SLIs returned to baseline at 09:35. A dashboard showing only 10-minute buckets hides whether errors dropped at 09:31 or 09:39.

Improvements:

- Retain raw/short-window data per policy.
- Use multiple resolutions.
- Annotate rollback start and completion.
- Display event time vs. aggregation boundaries.
- Avoid comparing 1-minute metrics directly to 10-minute metrics without explanation.
- Use business probes to verify user journeys.

## 32. Cohort, Region, and Severity Mix

Service-wide aggregates can mask a critical cohort. An incident blocking 100% of a small tenant can vanish in high global traffic. Conversely, a tiny cohort can produce dramatic error rates from few events.

Always inspect:

- Region / AZ.
- Tenant / cohort per policy.
- Critical user journeys.
- Service version.
- Request class.
- Severity / impact category.
- Traffic volume.
- Dependency paths.

When comparing MTTR across months, account for severity mix. A month with many minor incidents can show a lower mean than a month with one broad outage even when response capability is unchanged.

## 33. Overlapping Incidents and Shared Causes

Two incidents may overlap in time or share an underlying failure mode. Never sum durations naively when measuring total user impact duration.

Example:

- Incident A: 09:00–10:00, Region A.
- Incident B: 09:30–10:30, Region B.
- Service-wide user journeys experienced continuous impact 09:00–10:30.

Summing per-incident durations gives 120 minutes, whereas wall-clock duration with at least one active impact is only 90 minutes. Pick the metric matching the question: per-incident workload, total user impact, service-wide degraded time, or responder effort.

## 34. Mean, Median, and Percentiles

Means are pulled upward by outliers. Medians describe the midpoint incident. P90/P95 capture tail response and recovery times.

Example durations of 5 incidents: 10, 12, 15, 18, and 120 minutes.

- Mean = 35 minutes.
- Median = 15 minutes.
- P90 depends on percentile method; with nearest-rank across 5 samples, P90 is 120 minutes.

That 120-minute incident matters greatly even though the median is 15 minutes. Reports should pair counts, medians, and relevant percentiles instead of hiding tails behind a single number.

## 35. Avoid Metric Gaming and Unfair Comparisons

Metrics get gamed when turned into isolated targets:

- Declaring incidents late to shrink lifecycle duration.
- Marking recovery before data validation completes.
- Closing incidents early and opening separate follow-ups.
- Merging or splitting incidents to manipulate counts.
- Dropping failing cohorts from denominators.
- Downgrading severity to improve KPIs.
- Measuring page ACK alone while ignoring customer impact.
- Prioritizing easy-to-recover incidents to polish MTTR.

Use balanced metric sets, keep definitions stable, and audit key timestamps. Metrics should drive learning, not incentivize hiding impact.

## 36. Data Sources and Provenance

Common sources:

- Synthetic monitors and real-user monitoring.
- Metrics/time-series backends.
- Alert managers and paging providers.
- Incident management systems.
- Chat/bridge transcripts per policy.
- Deployment/change controllers.
- Application logs/traces.
- Database audit/replication metadata.
- Business ledgers/reconciliation.
- Customer support timestamps.

For every anchor, store source ID, raw timestamp, ingestion time, time zone, collector/version, and confidence. If two sources conflict, record the discrepancy and selection rule instead of silently picking one.

## 37. Timeline Spreadsheet and Formulas

A tracking sheet can use these columns:

| Column | Content | Formula / Notes |
| --- | --- | --- |
| A | Event ID | Unique key |
| B | Event name | Standardized anchor |
| C | Event time UTC | Normalized raw timestamp |
| D | Ingestion time UTC | If available |
| E | Source | Evidence source |
| F | Confidence | Confirmed/estimated/unknown |
| G | Offset | Clock correction if any |
| H | Notes | Limitations, context |

Spreadsheet duration examples:

- Impact → alert: `AlertTime − ImpactStart`.
- Alert → page: `PageTime − AlertTime`.
- Page → ACK: `AckTime − PageTime`.
- Impact → mitigation complete: `MitigationComplete − ImpactStart`.
- Impact → verified recovery: `RecoveryVerified − ImpactStart`.

Do not calculate if either anchor is blank. Leave blank or return `UNKNOWN`; never treat blank as zero.

## 38. Pseudocode for Calculating Timeline Metrics

~~~python
# Illustrative pseudocode; timestamps already normalized to UTC.
def duration_minutes(events, start_key, end_key):
    start = events.get(start_key)
    end = events.get(end_key)

    if start is None or end is None:
        return None  # UNKNOWN / NOT YET OBSERVED

    if end < start:
        raise ValueError("timestamp_order_or_clock_quality_error")

    return (end - start).total_seconds() / 60.0


metrics = {
    "impact_to_alert_min": duration_minutes(
        events, "impact_start", "alert_fired"
    ),
    "alert_to_page_min": duration_minutes(
        events, "alert_fired", "page_delivered"
    ),
    "page_to_ack_min": duration_minutes(
        events, "page_delivered", "acknowledged"
    ),
    "impact_to_mitigation_min": duration_minutes(
        events, "impact_start", "mitigation_completed"
    ),
    "impact_to_verified_recovery_min": duration_minutes(
        events, "impact_start", "recovery_verified"
    ),
}
~~~

Production implementations must handle uncertainty ranges, time-zone parsing, duplicate events, clock corrections, partial incidents, and auditing. Never overwrite raw timestamps with adjusted values.

## 39. Incident Metrics Report Template

~~~markdown
# Incident metrics review — <incident-id>

## Scope
- Service / region / cohort:
- Incident severity:
- Measurement window:
- SLO/SLI definition and version:
- Timezone:
- Data sources:

## Timeline anchors
- Impact start (confidence/range):
- First signal:
- Alert fired:
- Page delivered:
- ACK:
- Incident declared:
- Mitigation started/completed:
- Service restored:
- Recovery verified:
- Incident closed:

## Time metrics
| Metric | Definition | Result | Source/confidence |
| --- | --- | --- | --- |
| Time to actionable alert | | | |
| Page delivery latency | | | |
| Time to acknowledge | | | |
| Time to mitigation | | | |
| Time to verified recovery | | | |

## SLI and budget
- Eligible events:
- Good/bad events:
- Error ratio:
- SLO target/window:
- Error budget:
- Budget consumed:
- Burn rate/window:
- Attribution confidence:

## Data quality and limitations
- Clock skew:
- Ingestion delay:
- Sampling:
- Missing/late/duplicate events:
- Denominator limitations:
- Overlapping incidents:
- Uncertainty range:

## Findings and actions
- What the data supports:
- What remains unknown:
- Action / owner / due date:
- Retest evidence:
~~~

## 40. Exercise A: Calculate Durations from Incident Timeline

Use the dataset in Section 7. Calculate these durations:

1. Impact to first synthetic signal.
2. Impact to actionable alert.
3. Alert fired to page delivered.
4. Page delivered to ACK.
5. Impact to ACK.
6. ACK to incident declaration.
7. Impact to mitigation start.
8. Rollback execution duration.
9. Impact to mitigation completion.
10. Impact to aggregate SLI baseline.
11. Impact to recovery verified.
12. Incident declared to closure.

State start/end points explicitly and never collapse distinct metrics under a single generic MTTD/MTTR label.

## 41. Exercise B: Calculate SLI, Error Budget, and Burn Rate

Use the time-bucket table in Section 17 and assume:

- SLO = 99.9%.
- SLO window = rolling 30 days.
- Total eligible requests over 30 days = 43,200,000.
- Error budget uses request-based SLI.
- Baseline error ratio = 0.1%.

Calculate:

1. Total eligible requests and bad events during the incident window.
2. Good events.
3. SLI and error ratio.
4. Allowed error ratio.
5. Total error budget.
6. Actual budget consumed.
7. Burn rate over the 70-minute window.
8. Baseline expected bad events in 70,000 requests.
9. Estimated excess bad events.
10. Why excess events do not automatically equal incident-attributable events.

## 42. Exercise C: Evaluate Data Quality

Suppose after calculating, the team discovers:

- Application node clock runs 40 seconds fast vs. UTC.
- Database audit clock runs 25 seconds slow vs. UTC.
- SLI pipeline ingestion lags by 20–90 seconds.
- Trace sampling was 10% during the incident.
- One shard lost metrics for 3 minutes.
- Two alert records share the same event ID due to retries.
- Impact start can only be narrowed to 08:59:30–09:00:30.
- Recovery verification timestamp has ±15 seconds uncertainty.

Answer:

1. Which timestamps must retain both raw and normalized values?
2. Can the 10% trace sample calculate total request failures?
3. How must duplicate alerts be handled?
4. How does the missing shard affect denominators and SLIs?
5. Should impact duration be reported as exactly 70 minutes?
6. Which metrics must carry low confidence or `unknown`?
7. What supplementary evidence raises confidence?

## 43. Answer Key and Interpretation

### 43.1. Exercise A Answers

| Question | Result |
| --- | ---: |
| 1 | 12 seconds |
| 2 | 3 minutes |
| 3 | 3 minutes |
| 4 | 2 minutes |
| 5 | 8 minutes |
| 6 | 4 minutes |
| 7 | 23 minutes |
| 8 | 8 minutes |
| 9 | 31 minutes |
| 10 | 35 minutes |
| 11 | 70 minutes |
| 12 | 68 minutes |

Results represent central durations from simulated timestamps. Impact start is an estimate; when using uncertainty ranges, durations starting from impact must carry the propagated margin of error.

### 43.2. Exercise B Answers

- Eligible requests = 70,000.
- Bad events = 3,030.
- Good events = 66,970.
- SLI = 66,970 / 70,000 = 95.6714%.
- Error ratio = 3,030 / 70,000 = 4.3286%.
- Allowed error ratio = 1 − 0.999 = 0.1%.
- Error budget = 43,200,000 × 0.001 = 43,200 bad events.
- Actual budget consumed = 3,030 / 43,200 = 7.0139%.
- Burn rate = 4.3286% / 0.1% = 43.2857x.
- Baseline expected bad events = 70,000 × 0.001 = 70.
- Excess estimate = 3,030 − 70 = 2,960 events.

Official budget consumption counts all bad events under the SLI. Excess estimate compares against baseline and does not replace official SLO math. Verify baseline, scope, cohorts, and overlapping failures before attributing all 2,960 events to the incident.

### 43.3. Exercise C Answers

1. Retain raw timestamps from application and database alongside measured offsets, normalized timestamps, and correction methods. Never overwrite raw evidence.
2. Do not use a 10% trace sample as a total denominator unless sampling is explicitly representative and properly weighted. Use authoritative request counters / SLI sources.
3. Deduplicate by event ID, keep an audit of duplicates/retries, and never delete raw records.
4. A shard missing metrics shrinks the denominator and skews error ratios. Flag data quality as degraded/unknown, check independent sources, and never count missing events as good.
5. No. Central duration is 70 minutes, while uncertainty spans `69m15s–70m45s`.
6. TTD, impact duration, SLI/burn on the missing shard, and durations built on uncorrected clocks require low confidence or `unknown`.
7. External synthetics, authoritative request counters, paging provider logs, deployment/controller audits, database replication metadata, and business reconciliation records.

### 43.4. Passing Criteria

Learners pass when they:

- Compute durations accurately with explicit definitions.
- Compute SLIs, error ratios, budgets, and burn rates accurately.
- Separate official budget consumption from baseline attribution.
- Avoid using trace samples as full populations inappropriately.
- Detect clock skew, ingestion delay, missing shards, and duplicates.
- Express uncertainty rather than false precision.
- State data limitations and missing evidence in conclusions.

## 44. Drill Matrix for Metric Calculation and Data Limitation Checks

The scenarios below serve for tabletops, permitted data replays, or synthetic datasets. Never alter production timestamps to polish KPIs. Each scenario needs objectives, data sources, metric definitions, expected calculations, observers, and evidence.

| ID | Scenario | Passing Condition |
| --- | --- | --- |
| **TL01** | Impact starts before incident declaration | Separates impact duration from incident lifecycle |
| **TL02** | Synthetic detects ahead of alert rule | Reports first signal and actionable alert separately |
| **TL03** | Alert fires, page delivery lags | Isolates alert delivery latency |
| **TL04** | Page arrives on time, ACK lags | Separates paging delay from acknowledgement |
| **TL05** | Fast ACK, late IC declaration | Measures declaration interval separately |
| **TL06** | Mitigation starts early, finishes late | Separates time to start from completion |
| **TL07** | Aggregate SLI recovers before data reconciliation | Avoids premature verified recovery |
| **TL08** | Incident closes long after recovery | Separates recovery time from closure time |
| **TL09** | Deployment finishes minutes before impact | Notes correlation without assuming causality |
| **TL10** | Event time differs from ingestion time | Selects timestamp suited to question and keeps both |
| **TL11** | Application clock runs ahead of UTC | Normalizes with offset and preserves raw timestamp |
| **TL12** | Database clock lags UTC | Notes uncertainty; prevents inverted ordering |
| **TL13** | Timestamp entered in ambiguous local time | Withheld from exact duration math until verified |
| **TL14** | Impact start known only within a range | Computes duration interval |
| **TL15** | Recovery has not happened when report runs | Marks `ongoing`/`right-censored` |
| **TL16** | Alert records duplicated by retries | Deduplicates by event identity with audit |
| **TL17** | SLI pipeline ingests late | Separates event window from dashboard freshness |
| **TL18** | One shard drops metrics | Marks denominator `incomplete`/`unknown` |
| **TL19** | Trace sampling changes mid-incident | Avoids treating sample as full population |
| **TL20** | Denominator drops suddenly | Checks missing traffic and eligibility |
| **TL21** | Health probes counted as eligible events | Enforces approved eligibility definition |
| **TL22** | Retries counted as separate requests | Evaluates event semantics vs. business operations |
| **TL23** | One region fails while service aggregate passes | Drills down to cohort/region |
| **TL24** | Small tenant shows high error ratio | Reports absolute counts alongside criticality |
| **TL25** | Two incidents overlap in time | Distinguishes per-incident duration vs. union impact |
| **TL26** | Shared dependency triggers multiple incidents | Avoids double-counting user impact |
| **TL27** | Mean skewed by one long incident | Reports median and tail percentiles |
| **TL28** | Severity mix shifts month-over-month | Avoids raw unstratified MTTR comparisons |
| **TL29** | Ongoing incident lacks recovery time | Excludes from completed-duration mean |
| **TL30** | Ticket created after customer impact started | Never uses ticket creation as impact start |
| **TL31** | Bridge opened prior to IC declaration | Separates operational coordination from formal declaration |
| **TL32** | Mitigation cuts errors yet introduces correctness bug | Tracks multiple SLIs and data outcomes |
| **TL33** | High burn rate during low-volume window | Checks denominator and synthetic evidence |
| **TL34** | Error count rises while error ratio falls | Reports both absolute volume and ratio |
| **TL35** | Baseline shifts with seasonality | Picks comparable baseline and notes limits |
| **TL36** | SLO query version changed mid-period | Versions metrics and reconciles baselines |
| **TL37** | Post-incident exclusion proposed | Prohibits retroactive SLO exclusions outside policy |
| **TL38** | Customer support report arrives late | Separates symptom time from report time |
| **TL39** | Paging provider timestamp lacks time zone | Verifies source semantics before computing |
| **TL40** | Alert fired timestamp rounded to minute | Avoids reporting false second-level precision |
| **TL41** | Data reconciliation finishes after service restore | Separates service restoration from verified recovery |
| **TL42** | Recovery verified while incident stays open | Separates recovery duration from lifecycle duration |
| **TL43** | Metric lacks source provenance | Lowers confidence; demands primary source evidence |
| **TL44** | KPI gamed by delaying declaration | Audits impact start; preserves fair definitions |
| **TL45** | Full timeline and SLI dataset review | Reports metrics, formulas, uncertainty, attribution, and data limits completely |

### 44.1. Evidence to Archive

- Incident ID and dataset/version.
- Timeline anchors, source IDs, and raw timestamps.
- Event, observation, ingestion, and decision times.
- Time zones, clock offsets, and uncertainty.
- Metric definitions, numerators, denominators, and windows.
- Formulas and calculation outputs.
- Sampling, missing, late, and duplicate handling.
- Attribution confidence and overlapping incidents.
- Observer notes, findings, and actions.
- Retest evidence after telemetry fixes.

## 45. Pre-Publication Incident Metrics Checklist

### Timeline and Definitions

- [ ] Impact start/end defined with sources.
- [ ] First signal, actionable alert, page, ACK, and declaration separated.
- [ ] Mitigation start/completion, service restored, and recovery verified separated.
- [ ] Incident closure not substituted for recovery.
- [ ] All durations have clear start/end points in the same time zone.
- [ ] MTTD/MTTA/MTTR explicitly defined; single incidents never called means.

### Data Quality

- [ ] Event time distinguished from ingestion time.
- [ ] Clock skew and time zones checked.
- [ ] Missing, late, and duplicate events handled and documented.
- [ ] Sampling and aggregation windows disclosed.
- [ ] Numerator/denominator and eligible-event definitions clear.
- [ ] Cohort/region coverage and freshness verified.
- [ ] Estimated timestamps include uncertainty ranges.

### Analysis and Interpretation

- [ ] SLIs, error ratios, error budgets, and burn rates calculated accurately.
- [ ] Official budget consumption separated from baseline attribution.
- [ ] Correlation not interpreted as root cause.
- [ ] Overlapping incidents and severity mix considered.
- [ ] Means paired with medians/percentiles where appropriate.
- [ ] No gaming motives or misleading presentation.
- [ ] Conclusions state clearly what data supports and what remains unknown.

### Improvements

- [ ] Timeline source of truth and schema standardized.
- [ ] Alert/page/ACK timestamps captured automatically.
- [ ] Impact start and recovery criteria measurable.
- [ ] SLI pipeline has data-quality/freshness monitoring.
- [ ] Actions have owners, deadlines, and retest evidence.
- [ ] Metric definitions reviewed after system changes.

## Summary

Calculating metrics from a timeline goes beyond subtracting timestamps. Analysts must define start and end anchors precisely, keep event time separate from ingestion time, verify clocks, understand denominators, and represent uncertainty. Metrics like time to detect, acknowledge, mitigate, restore, and verify recovery measure distinct phases; MTTD, MTTA, and MTTR carry meaning only when definitions and populations are disclosed.

In this exercise dataset, impact to actionable alert was 3 minutes, impact to ACK was 8 minutes, mitigation completed in 31 minutes, and recovery was verified at 70 minutes. Incident-window SLI was roughly 95.6714%, burn rate roughly 43.29x, and actual error budget consumption roughly 7.01% under the stated assumptions. Those figures still depend on the reliability of impact start, event coverage, denominators, clocks, and attribution. Strong reports always include formulas, sources, limitations, and unknowns so Incident Command and operational improvements rest on fair, solid ground.
