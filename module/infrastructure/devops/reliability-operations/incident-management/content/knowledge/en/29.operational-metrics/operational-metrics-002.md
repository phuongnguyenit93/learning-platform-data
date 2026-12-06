# Measuring Detection Time and Incident Recognition Latency

A service begins returning errors at 10:00. Monitoring samples every minute, the alerting rule only fires when errors persist for five minutes, the alert manager waits an extra interval to group alerts, the notification reaches on-call at 10:07, and the responder acknowledges at 10:10. If a report simply states "detected at 10:07", we cannot tell where the first three minutes went: telemetry had not observed it yet, the rule was waiting for qualification, the pipeline processed slowly, or notification delivery lagged.

Measuring detection time answers one core question: **from the moment impact begins until a system or human recognizes the incident reliably enough to act, how long did it take?** Recognition latency does not live in a single alert rule. It can accumulate across sampling, scraping, aggregation windows, rule evaluation, pending duration, event ingestion, alert grouping, routing, notification delivery, and acknowledgement.

This lesson belongs to the **Operational Metrics** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact severity classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson focuses on **measuring detection time and incident recognition latency** so operations teams can pinpoint bottlenecks along the entire path from impact to actionable signal and responder.

> **Principle:** Distinguish when impact began, when the first signal appeared, a valid detection event, alert firing, notification delivery, and acknowledgement. They are related, not identical timestamps. A metric must specify which segment it measures.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish impact onset, first observable signal, detection, alert firing, notification delivery, and acknowledgement.
2. Define time to detect/MTTD and segment-level latency metrics.
3. Decompose latency across instrumentation, sampling, scrape, aggregation, rule evaluation, pending duration, routing, and delivery.
4. Select appropriate data sources and event boundaries for each detection type.
5. Measure detection coverage, alert precision, false positives, missed detections, and detection source mix.
6. Distinguish metric-level alerts, log-based alerts, trace-based detection, synthetic monitoring, and customer reports.
7. Quantify the effects of evaluation windows, thresholds, burn rates, grouping, silences, inhibition, and deduplication.
8. Handle clock skew, event time, ingestion time, missing data, late events, and uncertainty.
9. Segment detection latency by service, severity, region, journey, cohort, and detection source.
10. Design dashboards, runbooks, and Game Days to improve detection without increasing alert fatigue.

## 1. Milestones on the Path from Impact to Response

An incident spans multiple timestamps. Consistent naming avoids using "detected" for every stage.

| Milestone | Meaning | Example |
| --- | --- | --- |
| **Impact began** | Actual impact starts per business/SLI definition. | First request in the cohort fails. |
| **Signal occurred** | Raw telemetry starts reflecting the abnormal condition. | Error counter begins rising. |
| **Signal observed** | Monitor/agent samples and sees the condition. | Scrape sees error ratio exceed baseline. |
| **Detection qualified** | Detection logic has sufficient evidence to treat as actionable. | Rule breaches threshold for the evaluation window. |
| **Alert fired** | Alert engine emits the alert event. | Alert manager logs firing event. |
| **Notification delivered** | Notification is successfully sent to destination. | On-call platform logs delivered. |
| **Acknowledged** | Responder accepts responsibility per tool semantics. | Primary on-call acknowledges. |
| **Response started** | Meaningful response activity begins. | Responder checks impact, pages TL, or runs runbook. |
| **Incident declared** | Incident is opened under formal process. | IC opens incident record. |

Detection is not always an alert firing. An engineer might spot an issue on a dashboard before a rule fires; support might report a problem before monitoring; a synthetic check might catch an error masked by aggregate metrics. The metric contract must specify what qualifies as a valid detection event.

## 2. Defining Time to Detect and Related Metrics

### Time to Detect / MTTD

Time to detect measures the elapsed time from impact onset to the first confirmed detection event per the contract.

**Time to detect = `detected_at` − `impact_started_at`**

When calculated across multiple incidents:
- mean time to detect: arithmetic average across valid incidents;
- median time to detect: midpoint value;
- p90/p95: tail latency of detection;
- detection coverage: fraction of in-scope incidents with a valid detection event.

Specify whether MTTD means mean time to detect or another variant. Some organizations use MTTD for mean time to discover; avoid comparing numbers when definitions differ.

### Metrics That Should Not Be Folded into MTTD

| Metric | Start | End | Question |
| --- | --- | --- | --- |
| **Time to detect** | Impact began | First valid detection | How long to recognize the impact? |
| **Time to alert** | Impact began | Alert fired | How long until the rule fired an alert? |
| **Alert delivery latency** | Alert fired | Notification delivered | How long did the alert take to reach on-call? |
| **Time to acknowledge / MTTA** | Notification delivered | Acknowledged | How long for on-call to acknowledge? |
| **Time to engage** | Detection or delivery per contract | First meaningful response action | How long until response truly started? |
| **Time to declare** | Detection | Incident declared | How long until formally entered into incident workflow? |
| **Time to diagnose** | Detection | Diagnosis confirmed | How long to identify the cause/fault domain? |

A team can have low MTTD yet high MTTA; or fast alert delivery yet slow detection due to long rule evaluation windows. Inspect each segment independently.

## 3. Decomposing Detection Latency

Typical automated detection pipeline:

~~~mermaid
flowchart LR
    A["Impact begins"] --> B["Instrumentation emits signal"]
    B --> C["Sampling / scrape / collection"]
    C --> D["Aggregation and rule evaluation"]
    D --> E["Pending / for duration"]
    E --> F["Alert fires"]
    F --> G["Grouping / inhibition / routing"]
    G --> H["Notification delivered"]
    H --> I["Responder acknowledges"]
    I --> J["Response action"]
~~~

Total time from impact to notification can be modeled as:

**T_notify = T_observe + T_collect + T_evaluate + T_pending + T_route + T_delivery**

Where:
- `T_observe`: from impact until metric/log/trace/synthetic reflects the event;
- `T_collect`: waiting for scrape, polling, or export;
- `T_evaluate`: waiting for query/rule evaluation;
- `T_pending`: duration the condition must persist before firing;
- `T_route`: grouping, inhibition, deduplication, and routing;
- `T_delivery`: provider/channel delivering notification to target.

This is an analytical model; not every system has strictly separated stages. Some platforms process in parallel, push events directly, or evaluate by windows. Use actual timestamps whenever available.

### Decomposition Example

Suppose:
- impact begins 10:00:00;
- probe detects on its 10:00:30 run;
- collector ingests at 10:00:34;
- rule evaluation completes at 10:01:00;
- pending duration finishes at 10:03:00;
- alert fires at 10:03:02;
- notification delivered at 10:03:08;
- responder acknowledges at 10:05:10.

Then:
- impact to signal observed: ~30 seconds;
- signal to ingestion: 4 seconds;
- ingestion to rule firing: 2 minutes 28 seconds;
- firing to delivery: 6 seconds;
- delivery to acknowledgement: 2 minutes 2 seconds;
- impact to alert firing: 3 minutes 2 seconds;
- impact to notification delivery: 3 minutes 8 seconds.

Do not call 3 minutes 8 seconds "MTTD" if the contract defines detection at the first valid signal observed at 10:00:30. That 3m 08s figure is time to notify.

## 4. Determining Impact Onset

MTTD is only meaningful if the start boundary reflects when impact began, not when the alert was created.

### Sources for Determining Impact Began

- First failed business transaction;
- first SLI breach per contract;
- first failing synthetic journey;
- customer cohort starting to fail operations;
- provider or dependency logging errors affecting consumers;
- support/customer report with reliable timestamp.

### Impact Onset Can Be an Interval

If a synthetic probe runs every 60 seconds:
- last successful probe: 10:00;
- first failing probe: 10:01.

Impact could have begun anywhere in (10:00, 10:01]. Do not assert 10:01 as the exact start time. You can:
- store lower bound and upper bound;
- use a midpoint/estimate if the metric requires a scalar;
- flag as estimated;
- report uncertainty.

### Never Substitute Trigger Time for Impact Time

Deploying at 09:55 does not mean impact started at 09:55. If errors appeared at 10:00, the metric must reflect impact evidence. Trigger/change time is a separate event, useful for causal analysis.

## 5. When Does a Signal Count as Detection?

A raw signal is not always a detection. A 5% CPU uptick may not be an incident; a single log exception may have succeeded on retry; an alert may be suppressed or not yet actionable.

### A Valid Detection Event Should Have

- signal tied to a defined user/service impact or risk;
- known condition/threshold and evaluation logic;
- traceable event timestamp and source;
- sufficient scope/service/cohort context to investigate;
- actionable alert or observer;
- clear false-positive policy.

### Tiers

| Tier | Description | Use as Detection End? |
| --- | --- | --- |
| Raw telemetry | Counter/log/span records an anomaly. | Only if the metric contract defines it so. |
| Observed anomaly | Monitor sees signal exceed baseline. | Possible, if sufficiently actionable. |
| Qualified alert | Rule meets conditions and fires. | Usually appropriate for automated alert detection. |
| Human discovery | Authorized person identifies an issue needing investigation. | Possible, if reliably logged. |
| Incident declared | Formal incident workflow begins. | Should not default to detection; usually occurs later. |

Metrics should record detection source and detection class. If an incident is detected by multiple sources, use the earliest valid detection per deduplication rules while preserving all detection events for analysis.

## 6. Scrape, Polling, and Sampling Intervals

Latency can creep in even before rule evaluation.

### Pull-Based Collection

Monitors pull metrics periodically:
- a 15-second scrape interval can wait nearly 15 seconds to sample;
- unreachable targets can cause scrape timeouts;
- collector queues/backpressure delay samples reaching the backend;
- relabeling/filtering can drop required series.

### Polling

An integration checks an external provider/API periodically:
- polling every 5 minutes can miss or delay detection of short incidents;
- provider rate limits can stretch the actual interval;
- a poll job can die silently if the dashboard does not alert on the poller itself.

### Push/Stream

Agents or event sources emit data:
- events may buffer during network disruptions;
- queues can back up;
- retries may create duplicates;
- source clocks may drift;
- ingestion pipelines may experience lag.

### Interval Trade-Offs

Shorter intervals can reduce detection delay but increase:
- telemetry and cardinality cost;
- load on target/endpoints;
- noise from transient spikes;
- data volume and storage cost;
- risk of probes adding load or causing side effects.

Select intervals based on criticality, expected failure duration, SLOs, and cost. Never crank every scrape interval down to the minimum without measuring impact.

## 7. Rule Evaluation, Windows, and Pending Duration

A rule may require multiple samples or a sustained breach period before firing.

### Components

- **Evaluation interval:** how often the rule is recalculated.
- **Range window:** data span used to compute the expression.
- **Threshold:** condition considered abnormal.
- **Pending/for duration:** how long the condition must hold continuously before firing.
- **Lookback:** how far back the system looks during evaluation.
- **No-data behavior:** handling when samples are absent.
- **Recovery threshold/hysteresis:** condition to return to normal.

### Delay from Pending Duration

A 5-minute pending duration prevents paging on brief spikes, but delays detection by at least ~5 minutes after the condition first holds, plus evaluation/collection delay. For SEV-1, an overly long pending duration may be unsuitable.

### Do Not Arbitrarily Remove Pending Duration

Too short a pending duration increases false positives and alert fatigue. Choose based on:
- severity of impact;
- normal transient behavior;
- failure propagation speed;
- ability to roll back/mitigate;
- SLO burn rate;
- whether multi-tier fast and slow alerts exist.

## 8. Thresholds, Baselines, and Anomaly Detection

### Static Thresholds

Example: error ratio > 5% for 3 minutes. Easy to explain, but may fail under low traffic or seasonality.

### Relative/Baseline Thresholds

Compares against hourly/daily/seasonal baselines. Can catch unusual deviations, but depends on baseline quality and historical data.

### Anomaly Detection

Uses models or algorithms to spot deviations. Requires understanding:
- training window;
- seasonality;
- cold start;
- model updates;
- false-positive behavior;
- explainability and fallbacks.

### Multi-Window / Multi-Burn-Rate

SLO burn-rate alerts pair short and long windows to balance fast detection with high confidence. Specify:
- SLO target;
- eligible event denominator;
- burn-rate threshold;
- short/long windows;
- notification severity;
- evaluation cadence.

Never copy thresholds from another service without accounting for traffic, SLOs, and failure modes.

## 9. Alert Grouping, Deduplication, Inhibition, and Silence

An alert firing does not guarantee an individual notification for each event.

| Mechanism | Purpose | Detection Latency Risk |
| --- | --- | --- |
| **Grouping** | Bundle related alerts into one notification. | May wait for group interval before sending. |
| **Deduplication** | Collapse repeated events by fingerprint/key. | Overly broad keys can hide new incidents. |
| **Inhibition** | Suppress secondary alerts when a higher-level alert fires. | Faulty rules can suppress critical alerts. |
| **Silence** | Pause notifications by matcher/time. | Expired silences or broad selectors can mask alerts. |
| **Routing** | Select team/receiver by labels. | Unmatched routes or slow fallbacks. |
| **Repeat interval** | Re-send notifications for unresolved alerts. | Do not confuse repeats with initial detection. |

Metrics must distinguish alert firing time from notification delivery time. Always inspect suppressed or silenced alerts during incident reviews to see whether the system detected the fault without notifying humans.

## 10. Notification Delivery and Acknowledgement

### Delivery Latency

From alert firing to notification delivered. Sources include the alert manager, paging platform, SMS/email/chat providers, or mobile push.

### Acknowledgement Latency

From notification delivered to responder acknowledgement. Reflects on-call workflows, routing, coverage, and tool ack semantics.

### States to Distinguish

- delivered: provider confirms dispatch;
- accepted: receiver endpoint accepted the request;
- viewed: on-call opened the notification;
- acknowledged: responder took ownership;
- engaged: responder began acting;
- escalated: alert moved to another target.

An email delivered successfully does not prove the on-call engineer read it. A chat message appearing does not prove someone claimed it.

## 11. Detection Across Metrics, Logs, Traces, Synthetics, and Business Signals

| Detection Source | Strengths | Limitations |
| --- | --- | --- |
| **Metrics** | Trends, rates, saturation, SLO burn, aggregation. | Sampling/windows; limited per-request context. |
| **Logs** | Error details, exceptions, event context. | Volume, parsing, sampling, log delay. |
| **Traces** | End-to-end dependency path and latency breakdown. | Sampling may drop rare errors; instrumentation coverage. |
| **Synthetics** | Proactive user journeys even with zero real traffic. | Probes do not cover all users/cohorts; side effects. |
| **Business events** | Payment/order/completion and data correctness. | Events can lag; requires privacy and domain semantics. |
| **Customer/support reports** | Catches real-world issues in specific cohorts. | Depends on users reporting; timestamps often estimated. |
| **Provider signals** | External dependencies/APIs and integration failures. | Provider visibility/notifications can lag. |

No single detection source covers every failure mode. Layer complementary detectors, while avoiding overlapping duplicate alerts with unclear owners.

## 12. Detection Coverage and Observability Gaps

Detection coverage measures the proportion of in-scope incidents caught by an eligible detection source per contract.

**Detection coverage = incidents with valid detection / total known incidents in scope**

Define:
- whether total known incidents come from incident reviews, support, audits, or business records;
- which incidents are in scope;
- whether automated detection is tracked separately from human/customer detection;
- how duplicate and merged incidents are handled;
- whether incidents missing start/detection timestamps count toward coverage.

### Observability Gaps

An incident might only be discovered when a customer calls support. That does not necessarily mean zero telemetry existed; the metric might lack instrumentation, the threshold might be too high, the alert might be suppressed, or the cohort unsegmented.

Classify gaps:
- missing instrumentation;
- missing collection;
- query/threshold gap;
- alert routing/delivery gap;
- missing business signal;
- no owner/runbook;
- alert noise causing signals to be ignored.

## 13. Alert Precision, False Positives, and Missed Detections

Fast detection accompanied by excessive false alerts trains responders to ignore critical pages.

| Concept | Meaning |
| --- | --- |
| **True positive** | Alert accurately reflects an actionable condition per definition. |
| **False positive** | Alert fires without an actionable condition per policy. |
| **False negative** | In-scope incident missed by the detection mechanism. |
| **True negative** | No incident occurred and detector did not alert; hard to measure directly without ground truth. |
| **Precision** | True positives / all evaluated positive alerts. |
| **Recall** | True positives / all known positive incidents in the population. |

Precision/recall depend on ground-truth labels and how alerts map to incidents. An alert warning of risk before impact occurs can still be valuable; do not label it a false positive solely because no formal incident was declared.

### Balancing Metrics

- detection coverage;
- precision/actionability;
- missed incident count;
- alerts per incident;
- pages per on-call shift;
- duplicate/suppressed alert count;
- time to detect;
- alert delivery latency;
- acknowledgement latency;
- responder feedback.

Optimizing MTTD by blindly lowering thresholds reduces precision and drives up fatigue. Track quality alongside speed.

## 14. Detection via SLO Burn Rate

SLO-based alerting detects when a service is consuming its error budget faster than allowed.

### Concepts

- SLI measures the proportion of qualifying requests/events.
- SLO sets the target over a window.
- Error budget is the permitted failure allowance.
- Burn rate is the rate of budget consumption relative to the sustainable baseline pace.

Burn-rate alerts typically combine:
- a short window for fast reaction;
- a long window to filter transient spikes;
- multiple severities/routes by burn tier;
- a denominator large enough to avoid sample noise.

### Pitfalls to Avoid

- SLO denominator does not represent the user journey;
- low traffic causes wide ratio swings;
- retries distort numerator/denominator semantics;
- synthetic traffic mixed into production traffic;
- alerts watching only aggregates, missing tenant/region outages;
- thresholds without owners or unreviewed after SLO updates.

## 15. Synthetic Detection: Cadence, Coverage, and Probe Health

Synthetic probes generate controlled traffic to test availability or journeys.

### Design Questions

- Which regions/zones do probes run from?
- What is the execution interval?
- Does it test login, read, write, or end-to-end transactions?
- Do test accounts/tenants carry accurate entitlements?
- Could probes cause side effects?
- Are probe runners and their dependencies monitored separately?
- Are there enough vantage points to catch regional issues?
- Is failure confirmed from one probe or multiple locations?

### Probe Health

If the probe agent dies, dashboards can go silent and look falsely healthy. Track metrics for:
- probe execution count;
- last successful run;
- runner availability;
- execution latency;
- result ingestion delay;
- missing probe runs.

A probe that did not run is not a passing probe.

## 16. Detection from Customer Reports and Support

Customer reports are a real detection source, especially when telemetry is incomplete or issues are cohort-specific.

### Structured Recording

- report received time;
- customer-reported onset (estimated if necessary);
- service/journey/operation;
- affected cohort/region/client;
- evidence/reference;
- first known failed transaction if available;
- duplicate report linkage;
- detection source = customer/support/partner.

Do not treat report received time as impact start. Do not split multiple customer reports into separate incidents if they share a failure mode; apply incident correlation rules.

### Customer-Detected Latency

You can measure from impact onset to first customer report. This highlights detection gaps and user experience, though it is influenced by reporting behavior and support channels.

## 17. Severity-Aware Detection

Not all failures require the same detection latency or notification path.

| Impact Level | Example Detection Strategy |
| --- | --- |
| Critical / SEV-1 | Fast burn, critical-journey synthetics, immediate paging per policy. |
| High / SEV-2 | Multi-window alerts, on-call routing, time-bound escalation. |
| Moderate / SEV-3 | Dashboard/ticket/working-hours alert or appropriately tuned threshold. |
| Low / SEV-4 | Trend/report, backlog, or scheduled review. |

SEV must reflect impact, not just a metric value. A security or data-integrity issue may demand escalation even when request error rates are low. Detection policies must cover availability, correctness, security, and compliance signals.

## 18. Segmentation: Do Not Let Aggregates Mask Incidents

A service with 99.9% overall success can still leave one region or tenant completely down.

Segment detection by:
- service and operation;
- region/zone;
- tenant/customer cohort;
- client version/platform;
- dependency/provider;
- error class/status;
- request priority;
- business journey;
- severity;
- detection source;
- time of day/release/config version.

Keep cardinality bounded and protect privacy. Use standardized dimensions; never attach raw user identifiers to metric labels.

## 19. Clocks, Timestamps, and Uncertainty in Detection

Relevant timestamps:
- impact occurred time;
- signal event time;
- monitor observed time;
- collector ingestion time;
- rule evaluation time;
- alert firing time;
- notification delivery time;
- acknowledgement time.

Store in UTC and preserve raw timestamps/offsets when available. Check NTP/chrony and clock uncertainty. Multi-digit precision does not guarantee matching accuracy.

When events arrive late:
- use event time for impact/detection chronology when reliable;
- use ingestion time to measure pipeline delay;
- use processing time to measure stream/query delay;
- use report time for freshness.

Never build an incident timeline by sorting every event solely by ingestion timestamp.

## 20. Missing Data, Duplicates, and Suppressed Events

### Missing Telemetry

When a target stops scraping, distinguish:
- service down;
- exporter down;
- network partition;
- misconfigured scrape target;
- stale series;
- backend ingestion failure.

"No data" does not mean "healthy". Rules need a way to detect a dead telemetry pipeline.

### Duplicate Alerts

Deduplicate using stable fingerprints and incident correlation logic. Retain event counts to analyze noise; do not discard duplicate evidence.

### Suppressed Alerts

Explicitly log whether an alert was:
- silenced;
- inhibited;
- grouped;
- dropped due to route/config;
- throttled/rate-limited;
- delivery failed.

A suppressed alert may still count as rule-level detection, though not as a delivered notification to on-call. Metrics must keep them separate.

## 21. Detection Latency Dashboard

Dashboards should pinpoint where delay happens, not just display total MTTD.

### Suggested Panels

1. MTTD median/p90/p95 by service and severity.
2. Impact-to-first-signal.
3. Signal-to-ingestion latency.
4. Ingestion-to-alert-fired latency.
5. Fired-to-delivered latency.
6. Delivered-to-acknowledged latency.
7. Detection coverage and unknown impact start count.
8. Precision/actionability and false-positive rate.
9. Customer-detected vs. monitoring-detected mix.
10. Suppressed/silenced/undelivered alert count.
11. Probe execution coverage and last successful run.
12. Data freshness and collector lag.

### Dashboard Annotations

Annotate deploys, config changes, rule changes, silence windows, on-call schedule changes, collector incidents, and provider outages. If thresholds change, annotations prevent misleading before/after comparisons.

## 22. Incident Latency Breakdown Example

Hypothetical timeline:

| Event | Time |
| --- | --- |
| Last known healthy probe | 10:00:00 |
| First failed business request | 10:00:12 |
| Metric sample observed | 10:00:30 |
| Collector ingested sample | 10:00:36 |
| Rule evaluation | 10:01:00 |
| Alert pending completed | 10:03:00 |
| Alert fired | 10:03:02 |
| Notification delivered | 10:03:08 |
| Responder acknowledged | 10:05:10 |
| First response action | 10:05:40 |

Calculations:
- Impact-to-first metric observation = 18 seconds;
- observed-to-ingested = 6 seconds;
- ingestion-to-alert-fired = 2 minutes 26 seconds;
- fired-to-delivered = 6 seconds;
- delivered-to-ack = 2 minutes 2 seconds;
- impact-to-alert-fired = 2 minutes 50 seconds;
- impact-to-notification = 2 minutes 56 seconds;
- impact-to-response action = 3 minutes 28 seconds.

The last healthy probe at 10:00 and first failed business request at 10:00:12 provide concrete start evidence here. In practice, verify probe/request clocks and correlation.

## 23. Example: MTTD Drops While Detection Quality Degrades

Before the change:
- median MTTD 4 minutes;
- precision 90%;
- 8 pages per on-call shift.

After shortening pending duration and lowering thresholds:
- median MTTD 1 minute;
- precision 45%;
- 50 pages per shift;
- responders start ignoring alerts.

You cannot conclude detection improved from MTTD alone. Also evaluate:
- incident coverage;
- missed incidents;
- alert actionability;
- false positives;
- time to acknowledge;
- responder workload;
- user impact duration.

The goal is detecting early enough and reliably enough to act—not firing the fastest possible alert at any cost.

## 24. Runbook for Investigating Detection Delays

1. Select the incident and identify affected service/journey/cohort.
2. Establish impact start from evidence; record interval/confidence if imprecise.
3. Identify first valid detection event and source.
4. Retrieve raw signal timestamp, observed timestamp, and ingestion timestamp.
5. Check scrape/poll intervals, missing samples, and collector health.
6. Inspect rule expression, range window, evaluation interval, and pending duration.
7. Check alert firing, grouping, dedupe, inhibition, and silences.
8. Check route matching, notification delivery/retries, and provider status.
9. Check on-call delivery, escalation, and acknowledgement.
10. Compute segment-by-segment and total latencies.
11. Classify the bottleneck: instrumentation, collection, rule, routing, delivery, or human response.
12. Compare against similar incidents and severity/cohort baselines.
13. Propose threshold/cadence/route changes with owners and guardrails.
14. Test the detector via replay, synthetics, or Game Day.
15. Monitor precision, coverage, MTTD, and alert fatigue post-change.

## 25. Incident Command and Detection Responsibilities

| Role | Responsibility |
| --- | --- |
| **Incident Commander** | Assesses impact, severity, response, and escalation decisions. |
| **Technical Lead** | Identifies detectors, signals, rules, and technical bottlenecks. |
| **Observability Owner** | Telemetry pipeline, rule evaluation, alert quality, and dashboards. |
| **On-call Owner** | Routing, schedules, notification delivery, and acknowledgement. |
| **Service Owner** | SLIs, business journeys, critical signals, and detector coverage. |
| **Business Owner** | Confirms impact onset and user-visible failures when needed. |
| **Communications Lead** | Updates stakeholders on verified status. |
| **Scribe** | Timeline, sources, timestamps, confidence, and decisions. |

Improving detection usually requires collaboration across Service, Observability, and On-call teams. Do not blame responders for delays if alerts failed to route or telemetry never arrived.

## 26. Communicating During Slow Detection

### Initial Notice

~~~text
[INC-512] 10:08 ICT — Investigating
Operations has confirmed that some checkout requests have been impacted.
Initial monitoring signals and user reports are being correlated to
determine scope and onset time. The team is assessing impact and
mitigation options.
Next update: 10:25 ICT.
~~~

### Internal Update on Detection Gap

~~~text
10:20 ICT | Detection timeline
- Impact evidence: first failed checkout transaction 10:00:12.
- Metric observed: 10:00:30; collector ingest: 10:00:36.
- Alert fired: 10:03:02; notification delivered: 10:03:08.
- Acknowledged: 10:05:10.
- Main delay: rule pending window + response acknowledgement.
- Unknown: probe coverage for one region.
Owner: Observability + On-call. Next checkpoint: 10:40 ICT.
~~~

Do not blame on-call before verifying that alerts reached the right person, via the right channel, at the right time. If impact start is only estimated, state the certainty level clearly.

## 27. Scenario 1 — Scrape Interval Too Long

A service has a 5-minute scrape interval. An outage lasts 3 minutes and resolves itself, never appearing in a sample. Customers report failed transactions.

### Investigation

- Compare request/business events against scrape timestamps;
- check scrape interval, timeouts, and missing samples;
- verify whether counter metrics can use an appropriate rate/increase window;
- add synthetic/business events for critical flows;
- evaluate cost/load of increasing sampling frequency.

Do not just shrink intervals blindly; consider failure duration, service load, and the right signal type.

## 28. Scenario 2 — Pending Duration Delays Alert

A rule detects error ratio > 5%, but requires holding for 10 minutes before firing. A SEV-1 incident disrupts regional checkout.

### Investigation and Improvement

- Compare impact start, first sample, condition met, and alert firing;
- review transient false-positive history;
- pair a short fast-burn alert for critical impact with a slower confirmation alert;
- route severities appropriately;
- run a Game Day to test the detection/false-positive trade-off.

Do not remove pending durations from all alerts; tune them by severity and failure mode.

## 29. Scenario 3 — Alert Fires Without Routing

The rule fired at 11:00, yet no notification reached on-call because the `service` label did not match any route.

### Investigation

- alert labels and route matchers;
- default receiver/fallback;
- routing config changes/audit;
- notification delivery logs;
- silences/inhibition;
- schedule/target availability.

Time to detect may look good if detection ends at alert firing, while time to notify/on-call is poor. Fix the route and test end-to-end.

## 30. Scenario 4 — Overly Long Silence

A maintenance silence with a broad matcher remained active after maintenance finished. A production incident began during the silence window.

### Investigation

- silence owner, creation/expiry, and matchers;
- alert firing/suppressed history;
- maintenance scope and change records;
- alert coverage for affected services/regions;
- policy reviews and expiry guards.

Improve via bounded silences, mandatory owners, reasons, expirations, reviews, and alerts for expiring/overdue silences. Do not ban all silences if needed for valid maintenance.

## 31. Scenario 5 — Customer Report Precedes Monitoring

An enterprise tenant on an older client version experiences 100% errors, representing only 0.2% of total traffic. Aggregate error ratio never breaches threshold; a support ticket is the first detection.

### Investigation

- segment by tenant/client version/region;
- track business journey success and denominator by cohort;
- add synthetic coverage for client/tenant-specific paths;
- set thresholds/alerts for critical cohorts;
- record support report timestamp and impact estimate.

Do not rely solely on aggregate thresholds. Build critical-cohort detectors while keeping privacy and cardinality under control.

## 32. Scenario 6 — Telemetry Pipeline Dies While Dashboard Stays Quiet

The collector stops ingesting metrics. Dashboards freeze at the last value or show no data; the team assumes the service is healthy.

### Investigation

- last sample timestamp;
- collector/agent health;
- scrape target health;
- ingestion queue lag;
- backend freshness;
- no-data alerts and dead-man signals;
- independence of the monitoring path from the service path.

Add health checks for the telemetry pipeline and alert when data freshness exceeds thresholds. "No data" must be visually distinct from zero errors.

## 33. Scenario 7 — Fast Detection, Unreachable Responder

The alert fires on time, but primary on-call is mis-scheduled with no fallback configured. Notifications retry for 8 minutes.

### Investigation

- alert firing/delivery/ack timestamps;
- routing schedules and escalation policies;
- delivery provider health;
- fallback targets and retry behavior;
- on-call roster/ownership;
- test the paging channel.

This is a notification/response delay, not necessarily a detection delay. Track separate metrics and test escalations periodically.

## 34. Scenario 8 — Duplicate Alerts Cause Alert Fatigue

One incident spawns 200 alerts from multiple replicas, each with a distinct fingerprint. On-call is flooded with notifications and misses a critical alert.

### Investigation

- grouping labels/fingerprints;
- alert cardinality;
- dedupe behavior;
- root-cause vs. symptom alerts;
- notification grouping interval;
- critical alert inhibition/routing.

Design controlled grouping by incident/service/region, keep critical alerts isolated, and avoid suppressing root causes. Measure pages per incident, actionable rate, and time to acknowledge.

## 35. Game Day: Measuring the Full Detection Path

Assign roles: Incident Commander, Service Owner, Observability, On-call, Business Owner, and Scribe. Use a test/sandbox environment with timed injects:

1. **Minute 0:** A business journey starts failing for one tenant.
2. **Minute 2:** Metric signal appears, but scrape interval has not sampled yet.
3. **Minute 4:** Collector receives the sample late due to queue backlog.
4. **Minute 6:** Rule condition matches, but pending duration has not elapsed.
5. **Minute 8:** Alert fires, but grouping waits for the notification interval.
6. **Minute 10:** Notification route fails to match primary on-call.
7. **Minute 12:** Fallback delivery succeeds.
8. **Minute 14:** Responder acknowledges and identifies the impacted cohort.
9. **Minute 18:** Synthetic critical journey confirms scope.
10. **Minute 22:** Team applies a test mitigation.
11. **Minute 26:** Detection timeline is reconstructed from raw and ingestion timestamps.
12. **Minute 30:** IC requests MTTD, time-to-alert, delivery latency, MTTA, confidence, and bottleneck analysis.

### Evaluation

- Did the team separate impact start from first observed signal?
- Did they catch collector lag and rule pending delay?
- Did they detect route mismatch and fallback?
- Did they keep alert firing distinct from notification delivery?
- Did they separate detection delay from acknowledgement delay?
- Did they measure detection coverage by tenant/cohort?
- Did they record uncertainty and source for every timestamp?

## 36. Common Anti-Patterns

| Mistake | Consequence | Proper Practice |
| --- | --- | --- |
| Calling alert delivered the detection time. | Masks prior telemetry/rule delays. | Define first valid detection separately. |
| Calling a raw metric spike detection. | Counts unactionable signals. | Record signal observed vs. qualified detection. |
| Merging MTTD and MTTA. | Obscures whether the gap is in detector or on-call. | Measure impact-to-detect and delivered-to-ack separately. |
| Reducing pending duration for all rules. | False positives and alert fatigue. | Severity-aware thresholds and fast/slow alerts. |
| Measuring only aggregate service metrics. | Misses tenant/region/client cohorts. | Segment by critical journeys/cohorts. |
| Not alerting on the telemetry pipeline. | Monitoring dies while dashboards look calm. | Dead-man/no-data/freshness checks. |
| Silences without owner/expiry. | Alerts suppressed unexpectedly. | Bounded silences, audits, and expiry alerts. |
| Overly broad grouping. | Critical alerts delayed or swallowed. | Group by service/impact; preserve critical paths. |
| Using customer report time as impact start. | Underestimates impact duration. | Record report time and estimated onset separately. |
| Optimizing only MTTD. | Fast detection with low precision. | Balance coverage, precision, fatigue, and impact. |
| Not storing raw timestamps. | Unable to investigate clock/ingestion delays. | Keep raw + normalized + source metadata. |

## 37. Detection Assessment Checklist

### Impact and Events

- [ ] Impact start has evidence and confidence.
- [ ] First signal/observed time is recorded.
- [ ] Qualified detection event is defined.
- [ ] Detection source and scope/cohort are clear.
- [ ] Alert firing, delivery, acknowledgement, and response action are separated.

### Pipeline

- [ ] Instrumentation and sampling coverage are sufficient.
- [ ] Scrape/poll/export intervals and lag are measured.
- [ ] Rule evaluation/window/pending duration have an owner.
- [ ] Grouping/dedupe/inhibition/silences are audited.
- [ ] Route matching/fallbacks/escalation work.
- [ ] Notification provider delivery is monitored.
- [ ] Telemetry pipeline has dead-man/no-data checks.

### Metrics and Improvement

- [ ] MTTD, time-to-alert, delivery latency, and MTTA have contracts.
- [ ] Detection coverage, precision, and missed incidents are tracked.
- [ ] Dashboards show median/p90, counts, cohorts, and quality flags.
- [ ] Detector changes have test/rollout/rollback plans.
- [ ] Alert fatigue and responder workload are monitored.
- [ ] Postmortems assign owners/deadlines and retests.

## 38. Postmortems and Improving the Detection System

Postmortems should pinpoint exactly where latency occurred rather than simply writing "alert arrived late".

### Post-Incident Review Questions

1. When did impact begin, and what evidence supports it?
2. When did the first signal appear?
3. When did monitoring observe the signal?
4. Did collector ingestion or rule evaluation lag?
5. Was pending duration appropriate for the severity?
6. Was the fired alert affected by grouping, inhibition, or silences?
7. Did the route match the right owner and fallback?
8. Did the notification provider experience delivery delays?
9. When did the responder acknowledge and start acting?
10. Did the detector miss a cohort, region, or operation?
11. Did low precision/false positives cause responder fatigue?
12. Is the telemetry pipeline monitored independently?
13. Do metrics distinguish detection, notification, and acknowledgement?
14. What changes can be verified in a Game Day?

### Sample Actions

| Finding | Improvement | Verification |
| --- | --- | --- |
| Scrape interval too long. | Tune cadence for critical SLIs and check cost. | Inject failure shorter than the old interval. |
| Pending duration slows SEV-1. | Fast-burn alert alongside slow confirmation. | Game Day transient vs. sustained errors. |
| Route mismatch. | Default route, owner validation, and fallback. | Test alerts for each service label. |
| Lingering silence. | Owner, reason, expiry, and silence review. | Inject alert across maintenance boundary. |
| Tenant-specific issue hidden by aggregate. | Cohort synthetic/business signals. | Test tenant-only failure. |
| Collector pipeline lag. | Ingestion freshness alert and dead-man signal. | Queue backlog/collector stop drill. |
| Duplicate alerts. | Fingerprints/grouping and actionable alert review. | Simulate replica-wide symptoms. |
| Slow on-call delivery. | Escalation/fallback schedules and provider monitoring. | Off-hours test page delivery. |

Every action needs an owner, deadline, completion criteria, and retest. Never blame responders for slow acknowledgement when notifications never arrived; fix the detector, pipeline, routing, coverage, and on-call workflow.

## Key Takeaways

**Measuring detection time must start at impact onset and end at a clearly defined detection event; alert firing, notification delivery, and acknowledgement are distinct milestones.** Decompose latency across instrumentation, sampling/scraping, collection, rule evaluation, pending duration, grouping, routing, and delivery to locate the true bottleneck. Track MTTD, time-to-alert, delivery latency, MTTA, detection coverage, and alert precision together; low MTTD is insufficient if false positives and alert fatigue climb. Ensure no-data/telemetry pipelines are monitored, segment by journey/cohort, and store raw timestamps alongside ingestion times. **Good detection recognizes issues early enough, reliably enough, and delivers them to the right person who can act**, backed by clear metric contracts, sources, confidence levels, and verification tests.
