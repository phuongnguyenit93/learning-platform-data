# Defining Start Boundaries, End Boundaries, and Data Sources for Each Metric

During an incident review, two dashboards may report different recovery times. Dashboard A measures from the first alert firing to when pods become Ready; Dashboard B measures from when the first customer is impacted to when transactions succeed again. Both measurements may be calculated accurately according to their own formulas, yet they answer two different questions.

One report records MTTR as 18 minutes, while another records 47 minutes. The discrepancy may not be caused by bad data, but because one uses the time the incident was declared while the other uses the time impact began; one stops when mitigation is applied while the other stops when the business journey recovers. Without defining time boundaries and data sources, operational metrics easily lead to false conclusions, unfair comparisons, and misguided improvement decisions.

**Every metric needs an explicit measurement contract: what it measures, when it starts, when it ends, which data source it uses, what scope it applies to, and how missing or late data is handled.** The formula is only part of the definition. The semantics of timestamps, denominators, cohorts, timezones, reliability, and ownership determine whether a metric can actually be used to guide operations.

This lesson belongs to the **Operational Metrics** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management capabilities from detection, impact severity classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson focuses on how to define start boundaries, end boundaries, and data sources for each metric so teams can measure, interpret, and improve operational effectiveness consistently.

> **Principle:** There is no single "correct" timestamp for every metric. Choose timestamps that accurately reflect the question the metric needs to answer; explicitly document the source, accuracy, timezone, scope, and exception-handling rules. Never change a definition mid-period simply to make results look better.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Write a metric contract containing the name, purpose, unit, formula, start/end boundaries, denominator, source of truth, and owner.
2. Distinguish when an incident actually began, when it was detected, acknowledged, declared, mitigated, recovered, and closed.
3. Define appropriate boundaries for MTTD, MTTA, time to mitigate, time to recover, incident duration, detection coverage, and other operational metrics.
4. Distinguish event time, ingestion time, processing time, observation time, and report time.
5. Select appropriate data sources across monitoring, alert managers, logs, traces, deployment history, incident timelines, tickets, customer reports, and business systems.
6. Handle clock skew, timezones, missing timestamps, late-arriving events, duplicates, corrections, and uncertain data.
7. Define denominators, cohorts, severities, service boundaries, and aggregation windows to avoid invalid comparisons.
8. Design auditable dashboards, incident timelines, and metric catalogs.
9. Explain metric limitations and distinguish technical metrics from business impact.
10. Use metrics in postmortems to identify improvement opportunities without turning metrics into tools for blaming individuals.

## 1. Metric Contract: The Definition Agreement for a Metric

Before creating a dashboard or writing a query, write a metric contract. If two teams do not agree on what a metric is measuring, comparing numbers becomes meaningless.

### Minimum Fields

| Field | What Needs to Be Defined |
| --- | --- |
| **Metric name** | Unique, clear name, including unit if needed. |
| **Question/purpose** | The operational question the metric answers. |
| **Population/scope** | Service, environment, region, severity, customer cohort, or operation. |
| **Start boundary** | Which event/timestamp marks the start. |
| **End boundary** | Which event/timestamp marks the end. |
| **Formula** | Calculation, percentile/aggregation, and unit. |
| **Denominator** | The set of events/requests/incidents used as the denominator. |
| **Source of truth** | The system and field providing the authoritative timestamp/value. |
| **Fallback/unknown rule** | Handling missing, late, out-of-order, or unverifiable data. |
| **Window** | Aggregation period and display timezone. |
| **Owner** | The person/team responsible for the definition and data quality. |
| **Version/effective date** | Definition version and the date it takes effect. |

### Abbreviated Metric Contract Example

~~~yaml
metric_id: "incident.time_to_mitigate.v1"
name: "Time to mitigate"
question: "Elapsed time from when impact starts until impact is reduced below threshold"
unit: "minutes"
scope:
  service: "checkout-api"
  environment: "production"
  severity: ["SEV-1", "SEV-2"]
start:
  event: "impact_started"
  timestamp_field: "occurred_at"
end:
  event: "mitigation_verified"
  timestamp_field: "verified_at"
formula: "end_timestamp - start_timestamp"
aggregation: "median and p90 per calendar month"
source_of_truth:
  start: "incident_timeline"
  end: "incident_timeline"
denominator: "incidents with verified impact_started and mitigation_verified"
missing_data: "exclude from numeric aggregate; report count and reason separately"
timezone: "UTC for storage; local timezone for display"
owner: "Incident Management"
definition_version: 1
effective_from: "2026-12-01"
~~~

This metric contract is not a runnable configuration for a specific platform; it illustrates the fields that must be agreed upon. If a metric definition changes, increment the version and record the effective date so historical reports are not silently reinterpreted.

## 2. Incident Lifecycle and Milestones

An incident has many milestones, not just a single "start" and "end".

~~~mermaid
flowchart LR
    A["Impact begins"] --> B["Detected"]
    B --> C["Acknowledged"]
    C --> D["Incident declared"]
    D --> E["Mitigation applied"]
    E --> F["Mitigation verified"]
    F --> G["Service recovered"]
    G --> H["Business recovery verified"]
    H --> I["Resolved"]
    I --> J["Closed"]
~~~

Milestones can occur in a different order in some workflows. For example, a user report may arrive before an alert; a responder may begin mitigation before the incident is formally declared; a service may recover before the Business Owner confirms reconciliation. Do not force timestamps into an assumed sequence; record actual events and the relationships between them.

| Milestone | Meaning | Common Sources |
| --- | --- | --- |
| **Impact began** | Time when users/services began experiencing impact as defined. | SLI breach, transaction logs, synthetic checks, customer evidence. |
| **Detected** | Time when a system or human first recognizes an incident signal. | Alert firing, monitor event, support report. |
| **Acknowledged** | A person/team confirms receipt and responsibility for handling the alert. | Alert manager/on-call system. |
| **Incident declared** | The event is formally managed under the incident process. | Incident management record. |
| **Response started** | Accountable response activity begins. | Timeline, bridge/task log. |
| **Mitigation applied** | A change/action to reduce impact has been executed. | Change/audit/deployment record. |
| **Mitigation verified** | Evidence shows that impact has dropped according to criteria. | SLI, synthetic checks, business metrics. |
| **Service recovered** | The service meets defined technical criteria. | SLO/SLI, service health. |
| **Business recovered** | User journeys and business state meet criteria. | Business owner, transaction reconciliation. |
| **Resolved** | The IC confirms the incident no longer requires active response per policy. | Incident record/IC decision. |
| **Closed** | Documentation, ownership, follow-ups, and closure workflow are complete. | Incident management system. |

### Do Not Collapse Milestones Just to Get a Pretty Number

- Detected does not mean impact began.
- Acknowledged does not mean response has started.
- Mitigation applied does not mean mitigation was effective.
- Pod Ready does not mean service recovered.
- Service recovered does not mean business recovered.
- Resolved does not mean all postmortem actions are complete.
- Closed is a record-administration state, not the moment users stopped being affected.

## 3. Event Time, Ingestion Time, and Processing Time

Timestamps can describe different moments. Metric data often travels through agents, collectors, queues, stream processors, and warehouses; the time an event occurred may differ from when the system received or processed it.

| Timestamp Type | Meaning | Example |
| --- | --- | --- |
| **Occurred/event time** | When the event actually happened according to the origin source. | Request failed at 10:02:11. |
| **Observed time** | When a monitor/agent observed the condition. | Probe recorded failure at 10:02:15. |
| **Ingestion/received time** | When the collector/backend received the event. | Log backend received at 10:02:19. |
| **Processing time** | When the pipeline processed or computed the event. | Stream processor handled at 10:02:25. |
| **Acknowledged time** | When the on-call responder acknowledged the alert. | On-call clicked ack at 10:05:03. |
| **Recorded time** | When the incident system recorded the event on the timeline. | Scribe entered at 10:06:20. |
| **Report time** | When a dashboard/report generated or updated the result. | Monthly report aggregated the next day. |

### Which Timestamp for Which Metric?

- Time to detect should use the impact start and detection milestones defined in the contract; do not substitute ingestion time for event time if pipeline lag is significant.
- Alert delivery latency can use observed/firing time to received/delivered time.
- Acknowledgement time uses the alert notification/acknowledgement event.
- Incident response time uses the defined response-start event, not inferred from the first chat message unless a rule specifies it.
- Data pipeline freshness uses event time versus ingestion/processing time.
- Reporting freshness uses report update time versus the latest included event time.

### Store Both Raw Timestamps and Normalized Timestamps

Whenever possible, retain:
- raw timestamp from the source;
- normalized UTC timestamp;
- source system/event ID;
- original timezone/offset if available;
- ingest/processing timestamp;
- correction/quality flag.

Do not overwrite the raw timestamp during normalization. Doing so helps investigate clock drift, parser bugs, and late-arriving data.

## 4. Defining the Start Boundary: When Did Impact Begin?

This is often the hardest boundary to establish. An incident can begin before an alert fires, before on-call notices, and before the incident is declared.

### Ways to Determine Impact Start

| Method | Suitable When | Limitations |
| --- | --- | --- |
| **First SLI breach** | Clear SLI exists and telemetry has sufficient coverage. | Sampling/windows can delay or miss the initial moment. |
| **First failed user transaction** | Reliable business events and request outcomes exist. | Only covers instrumented flows. |
| **First synthetic failure** | Probes run regularly and test representative journeys. | Probe interval and location may not represent all cohorts. |
| **Customer-reported onset** | Telemetry is lacking or issue only affects a specific cohort. | Users may recall approximate times; confidence must be flagged. |
| **Known change/trigger time** | Verified causal relationship exists. | Deploy/change alone does not prove impact started simultaneously. |
| **Estimated interval** | Only known that impact occurred between two observations. | Should not pretend to have an exact point timestamp. |

### First Observed Failure Does Not Always Equal Impact Start

If a probe runs every 60 seconds, a first failure at 10:03 may only tell you that impact started between the last successful probe at 10:02 and the failed probe at 10:03. You should record:
- lower bound: last confirmed healthy timestamp;
- upper bound: first confirmed impacted timestamp;
- chosen estimate if the metric requires a single point;
- confidence/source.

For accurate reporting, you can record an uncertainty interval instead of a single timestamp.

### Example Start Rule

A "time to impact" metric can use the first verified user impact event. A "time to detect" metric should use the identified impact onset as the start boundary and the first valid detection event as the end boundary. If impact onset is only estimated, record the confidence level and do not present the result as exact to the second.

## 5. Defining the End Boundary: Mitigation, Recovery, or Closure?

An incident can have multiple "ends" depending on the question:

- **Mitigation end:** impact has been reduced below a temporary threshold.
- **Service recovery end:** service meets technical SLI/SLO criteria.
- **Business recovery end:** user journeys and business state are correct.
- **Incident resolved:** the IC ends active response per policy.
- **Incident closed:** records and governance tasks are complete.

### Choosing the End Boundary

| Metric/Question | Appropriate End Event |
| --- | --- |
| How long to reduce impact? | Mitigation verified. |
| How long for the API to recover? | Service recovered per SLI/SLO. |
| How long until users can complete their tasks again? | Business recovery verified. |
| How long was active incident response? | Resolved/IC decision. |
| How long until the incident record was finalized? | Closed. |
| How long until the backlog was cleared? | Backlog/business queue completion verified. |

### Mitigation Applied vs. Mitigation Verified

For example, at 10:20 the team shifts traffic to Region B. That is mitigation applied. At 10:24, the error rate and synthetic journey return below thresholds across the verification window—only then is it mitigation verified per the contract. Using only the command execution timestamp will underestimate the actual time required to reduce impact.

### Recovery May Continue After User Impact Stops

For example, the API recovers at 10:30, but payment reconciliation finishes at 13:00. You can report:
- time to service recovery;
- time to business recovery;
- time to reconciliation completion.
Do not replace all three with a single unexplained MTTR number.

## 6. Data Sources and Source of Truth

Every timestamp should have a designated data source. The best source is one that directly records the event with clear semantics and an audit trail.

| Source | Appropriate Events | Things to Check |
| --- | --- | --- |
| **Monitoring/SLI backend** | SLI breach, latency, error rate, availability. | Sampling, aggregation window, retention, labels. |
| **Alert manager** | Alert firing, routing, delivery, acknowledgement, resolve. | Deduplication, grouping, silence, delivery lag. |
| **Incident management system** | Declare, role assignment, decision, mitigation, resolved, closed. | Manual entry delay, audit history, timezone. |
| **Logs** | Request outcome, exception, transaction event. | Clock, sampling, retention, parsing, duplicate logs. |
| **Distributed traces** | End-to-end request path and span timing. | Sampling, missing spans, clock alignment. |
| **Deployment/change system** | Deploy, rollback, config change, approval, execution. | Planned vs. actual time, audit and target scope. |
| **Customer support/feedback** | User-reported onset and recovery. | Approximate time, affected cohort, duplicate tickets. |
| **Business database/ledger** | Order/payment/inventory/identity state. | Authoritative record, commit time, correction history. |
| **Queue/stream platform** | Publish, consume, ack, offset, backlog. | Event time vs. broker time, partition, replay. |
| **Synthetic monitoring** | Journey success/failure from probe location. | Probe interval, identity, test data, regional coverage. |
| **On-call platform** | Notification and acknowledgement. | Delivery vs. view vs. acknowledgement semantics. |

### Source of Truth Is Not Necessarily a Single System

The incident timeline can be the source of truth for declare/resolved; the monitoring backend for SLI breach; the alert manager for acknowledgement; deployment audit for mitigation execution; and the business ledger for transaction outcomes. Define an owner and field for each event. Never pick one dashboard as the source of truth for all timestamps merely out of convenience.

### Precedence Order When Sources Conflict

1. Clarify event semantics: are the sources referring to the exact same event?
2. Inspect raw events and audit history.
3. Check clock/offset and ingestion delay.
4. Compare correlation IDs/event IDs/business IDs.
5. Select the authoritative source according to the metric contract.
6. Document the conflict, uncertainty, and resolution; never silently pick the most flattering number.

## 7. Formulas and Boundaries of Incident Response Metrics

Acronyms like MTTD, MTTA, and MTTR are used with different meanings across organizations. A metric catalog must state the full name, start/end boundaries, and formula rather than just the acronym.

| Metric | Question | Start | End |
| --- | --- | --- | --- |
| **Time to detect / MTTD** | How long did it take to recognize the impact? | Impact began. | First valid detection. |
| **Time to acknowledge / MTTA** | How long did it take for someone to acknowledge the alert? | Alert delivered/fired per contract. | Acknowledged by responder. |
| **Time to engage/respond** | How long until response actually started? | Detection or incident declaration per contract. | First meaningful response action/role engaged. |
| **Time to mitigate** | How long did it take to reduce impact? | Impact began or response start, must be specified. | Mitigation verified. |
| **Time to service recovery** | How long for the service to reach technical recovery? | Impact began. | Service recovered verified. |
| **Time to business recovery** | How long until business workflows work properly again? | Impact began. | Business recovery verified. |
| **Incident duration** | How long did incident response last? | Incident declared. | Resolved. |
| **Time to close** | How long did it take to close the incident record? | Declared or resolved, per contract. | Closed. |
| **Time to reconcile** | How long to clear backlogged records/tasks? | Reconciliation started/impact window end. | Reconciliation verified complete. |

### Basic Formulas

For a single incident `i`:

- Time to detect = `detected_at` − `impact_started_at`
- Time to acknowledge = `acknowledged_at` − `alert_delivered_at`
- Time to mitigate = `mitigation_verified_at` − `impact_started_at`
- Time to service recovery = `service_recovered_at` − `impact_started_at`
- Time to business recovery = `business_recovered_at` − `impact_started_at`
- Incident response duration = `resolved_at` − `declared_at`
- Time to close = `closed_at` − `declared_at` (if the contract picks `declared` as start)

Units must be consistent: seconds, minutes, or hours. Store timestamps with sufficient precision; round only at the presentation layer, not before calculations when detailed analysis is required.

### Mean, Median, and Percentiles

- Mean is sensitive to very long incidents or outliers.
- Median describes a typical incident in a skewed distribution.
- p90/p95 reveal longer incidents and tail risk.
- Counts and distributions should be shown alongside averages.
- A weighted average by affected users/requests answers a different question than an unweighted per-incident average.

Never report only a single average MTTR figure.

## 8. Distinguishing MTTR: Repair, Restore, Recover, or Resolve?

MTTR is commonly expanded as Mean Time to Repair, Restore, Recover, or Resolve. These terms are not synonymous.

| Full Name | Meaning to Specify | Suggested End Boundary |
| --- | --- | --- |
| **Mean Time to Repair** | Time to fix the fault/root cause per defined process. | Fix deployed and verified. |
| **Mean Time to Restore** | Time to bring the service back to an acceptable level of service. | Service recovery verified. |
| **Mean Time to Recover** | Time to recover the service/system per organizational definition. | Recovery criteria met. |
| **Mean Time to Resolve** | Time to handle the incident until it reaches resolved status. | IC/incident record resolved. |

If an organization only uses "MTTR", the metric contract must explicitly state the expansion and boundaries. Do not compare Team A's MTTR (Restore) with Team B's MTTR (Resolve).

### Temporary Mitigation vs. Permanent Fix

A workaround may restore service before the root cause is fixed. For example, rolling back a release gets the API serving again; the permanent fix is deployed the next day. Measure separately:
- time to mitigate;
- time to restore;
- time to permanent remediation;
- time to close/postmortem completion if needed.

## 9. Detection: Detection Milestones and Alert Quality

Detection can come from automated alerts, synthetic checks, support, internal staff, partners, or business monitoring.

### Different Detection Milestones

- Signal observed: monitor first sees the condition.
- Alert condition met: rule exceeds threshold for the required evaluation duration.
- Alert fired: alert manager emits the event.
- Alert delivered: notification is sent to the target.
- Alert received/viewed: on-call receives or opens the notification.
- Alert acknowledged: responder accepts responsibility.
- Incident declared: incident process is triggered.

A "time to detect" metric should not use alert delivered as the detection end if the system already recognized the fault earlier. Conversely, a "time to notify on-call" metric should use alert delivered.

### Detection Quality Metrics

| Metric | Start/End or Formula |
| --- | --- |
| Detection coverage | Incidents detected by monitoring / total known incidents, within defined scope. |
| Alert precision | Actionable alerts / alerts reviewed, per classification rules. |
| False positive rate | Alerts with no actionable condition / alerts evaluated. |
| Alert delivery latency | Delivered time − fired time. |
| Acknowledgement latency | Acknowledged time − delivered time. |
| Detection source mix | Incident counts by monitoring, customer, partner, internal report. |
| Silent failure rate | Known incidents with no alert before report/impact threshold, per definition. |

False positives/negatives must be clearly defined; an alert that did not result in a declared incident can still be useful if it prevented an outage.

## 10. Response and Acknowledgement: Do Not Confuse "Seen" with "Handled"

A notification may be sent to multiple people; someone may open it without taking ownership. Another person may begin investigating on a dashboard before clicking acknowledge.

The metric contract must specify:
- whether notification delivered or alert fired is the start;
- whether an acknowledged event means the responder took responsibility or merely clicked a button;
- whether first responder engaged is measured separately;
- how alerts are deduplicated/grouped;
- whether reassignment/escalation resets MTTA;
- whether an incident with multiple alerts is measured at alert-level or incident-level.

### Example

Alert A fired at 10:00, was delivered to primary on-call at 10:00:05, and was acknowledged at 10:03. The on-call engineer started checking dashboards at 10:01 before clicking acknowledge. Then:
- alert delivery latency = 5 seconds;
- acknowledgement latency = 2 minutes 55 seconds;
- first investigation action could be 1 minute if that event is reliably recorded.
Three metrics answer three different questions.

## 11. Mitigation, Recovery, and Resolution

### Mitigation

Impact-reduction actions may include:
- rollback/disabling a feature;
- routing traffic to a healthy region;
- rate limiting/load shedding;
- disabling an integration;
- switching to read-only/degraded mode;
- restarting an instance;
- restoring capacity;
- invalidating or temporarily bypassing a cache;
- blocking operations that risk creating further corrupted data.

The metric end must be when the action is verified effective, not merely when the command was run.

### Service Recovery

Defined based on technical SLI/SLO criteria:
- error rate returns below threshold;
- latency meets target;
- throughput/capacity is stable;
- dependency connections are healthy;
- synthetic/API checks pass;
- no retry or restart storms.

A sufficiently long verification window is needed to prevent a brief green blip from ending the metric prematurely.

### Business Recovery

Defined based on outcomes:
- user journeys complete end-to-end;
- transaction/order/payment state is accurate;
- queue/webhook/batch backlogs are draining with no unowned items;
- permissions/tenant isolation are correct;
- data reconciliation passes;
- affected customer cohorts are verified.

### Resolution

The IC ends active response per policy once the Definition of Done (DoD) is met or remaining work is handed off to owned follow-up items. Resolution time is not when the final postmortem action item is completed.

## 12. Defining SLI/SLO and Measurement Windows

- **SLI:** an observed measure of service level, such as request success rate, latency, or journey completion.
- **SLO:** the target for an SLI over a measurement window.
- **SLA:** a commitment to customers/partners, which may carry separate terms and consequences.
- **Error budget:** the allowable amount of failure to meet the SLO target within a period, as defined by the organization.

### Must Specify

- eligible events and excluded events;
- numerator/denominator;
- success criteria;
- window (rolling 30 days, calendar month, per release);
- aggregation method;
- labels/cohorts;
- treatment of retries, canceled requests, and synthetic traffic;
- source and data freshness.

### Availability SLI Example

If a contract defines eligible requests as production requests for the checkout operation, the numerator as requests completing successfully per the business/API contract, and the denominator as all eligible requests in the window:

Availability SLI = successful eligible requests / total eligible requests.

Never ad-hoc exclude 5xx responses, timeouts, or failed requests from the denominator because they make the SLI look bad. Exclusions must be predefined, justified, and audited.

## 13. Denominator: Just as Important as the Numerator

Two reports can have the exact same number of successes yet report different rates because their denominators differ. The denominator must reflect the population actually being measured.

### Decisions to Define

- requests or unique users?
- incidents or alerts?
- transaction intents or HTTP attempts?
- all tenants or only active tenants?
- production only or including staging?
- are retries counted as separate requests?
- are synthetic probes counted in user traffic?
- do canceled/abandoned journeys belong in the population?
- are internal health checks excluded from the denominator?
- how are partial successes/pending states counted?

### Example

In one hour:
- 9,500 successful requests;
- 300 failed requests;
- 200 retry requests that succeeded after an initial failure.

If the denominator is all attempts: 10,000 requests, success rate may be calculated as 9,700/10,000 = 97%.
If the denominator is logical business intents: the 200 retries must be deduplicated by intent ID to determine the final outcome; the resulting rate may differ significantly.

Never mix request attempts and business intents in the same metric.

## 14. Incident-Level, Alert-Level, Request-Level, and User-Level Metrics

| Grain | One Row Represents | Used When |
| --- | --- | --- |
| **Alert-level** | One alert instance/firing. | Delivery, acknowledgement, alert noise. |
| **Incident-level** | One managed incident. | MTTD, MTTA per incident, duration, severity. |
| **Request-level** | One request attempt. | Availability, latency, error rate. |
| **Transaction-level** | One business intent/transaction. | Completion, duplicates, payment outcomes. |
| **User-level** | One user or account in a cohort. | User impact, affected population, journey success. |
| **Service-level** | One service/operation/region in a window. | SLI/SLO, saturation, throughput. |
| **Change-level** | One deployment/config/feature change. | Change failure rate, rollback, lead time. |

A single incident can trigger 30 alerts and affect millions of requests. Do not treat alert count as incident count; do not treat request count as affected user count. Choose the grain before calculating.

## 15. Data Sources: Event Catalog and Mapping

Build an event catalog for milestones used in metrics.

| Event Type | Canonical Timestamp | Source | Owner |
| --- | --- | --- | --- |
| impact_started | occurred_at or interval bounds | SLI/business evidence | Service/SRE |
| detected | observed_at/fired_at | Monitoring/alert manager | Observability |
| acknowledged | acknowledged_at | On-call platform | On-call owner |
| declared | declared_at | Incident management system | IC/Scribe |
| response_started | action_started_at | Incident timeline/task system | Response lead |
| mitigation_applied | executed_at | Change/audit system | Operator |
| mitigation_verified | verified_at | SLI/business check | TL/Business |
| service_recovered | recovered_at | SLI/SLO verification | Service Owner |
| business_recovered | verified_at | Business/ledger/reconciliation | Business/Data Owner |
| resolved | resolved_at | Incident management system | IC |
| closed | closed_at | Incident management system | Incident process owner |

### Mappings Must Have a Schema Version

If a system renames a field from `timestamp` to `occurred_at`, or changes the semantics of an event, version the schema/mapping. Never reuse a field with the same name for a different meaning.

## 16. Clock Synchronization and Timezones

Timestamps are only comparable when you understand timezone, precision, and clock accuracy.

### Practical Rules

- Store canonical timestamps in UTC with explicit offset/format.
- Display in the reader's local timezone; never alter the stored raw value.
- Record the clock source and NTP/chrony status when metrics are sensitive to seconds.
- Synchronize host/container/provider clocks.
- Never mix local times without offsets with UTC.
- Store actual precision; do not assume microsecond accuracy if the source only logs seconds.
- Handle daylight saving time in regions where it applies.
- Document clock uncertainty if sources can drift.

### Clock Skew

If Node A is 40 seconds fast and Node B is 25 seconds slow, log ordering can appear inverted. For cross-service events, prioritize trace context, broker sequences/offsets, transaction IDs, and authoritative commit times where applicable; do not simply sort raw timestamps and infer causality.

### Precision Is Not Accuracy

A timestamp with 6 decimal places does not mean the clock is accurate to the microsecond. Distinguish:
- precision: level of representation detail;
- accuracy: closeness to true time;
- resolution: smallest measurement step;
- uncertainty: potential margin of error.

Do not report MTTD as 3.274 seconds as if it were exact to the millisecond when the probe interval is 60 seconds.

## 17. Late-Arriving Events, Duplicates, and Out-of-Order Data

Events can arrive late due to buffering, network partitions, offline agents, retries, or pipeline backlogs.

### Handling Late-Arriving Events

- Compute metrics by occurred/event time when the question concerns when the event happened.
- Use ingestion time to measure pipeline lag.
- Allow watermarks/grace periods if stream pipelines need to wait for late events.
- When a published report is updated, record the revision and correction timestamp.
- Never silently alter historical figures without an audit trail.

### Duplicate Events

An alert may be re-sent; an incident system may receive duplicate webhooks. Deduplicate using an event ID or stable key with clear semantics. Do not deduplicate two distinct events solely because their timestamps and messages look identical.

### Out-of-Order Events

For example, `mitigation_verified` reaches the pipeline before `mitigation_applied` due to collector delay. Do not reorder the timeline based on ingest order. Use event time and causal references; if indeterminable, attach a quality flag.

## 18. Missing Data and Estimated Timestamps

Not every incident has complete start/end timestamps.

### Data States

- **Verified:** direct evidence and trustworthy source exist.
- **Estimated:** estimated from an interval or indirect source.
- **Unknown:** insufficient evidence to determine.
- **Not applicable:** the metric does not apply to this incident.
- **Invalid:** timestamp unusable due to corruption/schema error.
- **Corrected:** value corrected with audit trail and reason.

### Reporting Rules

- Never replace Unknown with 0.
- Never set start = detected without evidence that impact began then.
- Never set end = resolved if the metric requires business recovery.
- Report coverage: incidents with valid metric / total incidents in the population.
- Report counts and reasons for missing/estimated values separately.
- Lower/upper bounds may be used for start/end intervals.
- Never drop incidents with missing data from reports without disclosing coverage.

### Example

A customer reports at 10:30 that an error has been occurring for "about 10 minutes". The first alert fired at 10:24, and the last successful probe was at 10:20. You can record:
- impact start lies within 10:20–10:24 or is estimated from evidence;
- detection at 10:24;
- customer report at 10:30;
- low/medium confidence depending on source.
Do not record an exact start of 10:20 just because that was the last successful probe.

## 19. Aggregation: Mean, Median, Percentiles, and Weighted Metrics

### Mean

Total duration / number of valid incidents. Easy to understand, but pulled upward by very long incidents.

### Median

Middle value of the distribution. Useful for representing a typical incident when data is skewed.

### Percentile

p90/p95 show the tail: 90%/95% of observations fall at or below that threshold under the chosen percentile method. Document the percentile algorithm if systems differ.

### Weighted Metrics

Impact duration can be weighted by affected requests, users, or transactions. This answers a different question than a per-incident average.

Example:
- Mean time to restore per incident: each incident has equal weight.
- User-weighted impact duration: an incident affecting 100,000 users carries far more weight than one affecting 10 users.
- Request-weighted error budget burn: calculated over eligible request volume.

Do not substitute weighted and unweighted metrics for each other without stating it clearly.

## 20. Aggregation Windows and Cohorts

Hourly/daily/monthly metrics require defining window boundaries:
- rolling window or calendar window;
- UTC or local timezone;
- whether incidents are attributed by start time, end time, or window overlap;
- which month receives an incident spanning two months;
- whether a reopened incident counts as one episode or multiple;
- whether a multi-service incident creates one record or multiple service-level records;
- when severity changes mid-incident, whether to use declaration severity or peak severity;
- whether canceled/duplicate incidents are excluded.

### Example of an Incident Spanning Two Months

An incident begins on Jan 31 at 23:50 UTC and resolves on Feb 1 at 00:30 UTC:
- reporting by start month assigns the entire incident to January;
- reporting by resolution month assigns it to February;
- service impact minutes can be prorated across each window;
- monthly incident count requires a clear rule.

Do not vary rules from dashboard to dashboard.

## 21. Severity, Multi-Service Incidents, and Reopened Incidents

### Severity

Metrics broken down by SEV must specify whether they use:
- severity at declaration;
- highest severity reached during the incident;
- severity per time interval;
- customer impact-based severity per policy.

If an incident is upgraded from SEV-3 to SEV-1, reporting should preserve the transition history and choose one consistent rule per metric type.

### Multi-Service Incidents

One incident may affect the API gateway, identity, checkout, and payments:
- incident-level duration is counted once;
- service-level impact durations may differ;
- each service has its own start/end;
- dependency root cause and customer impact do not necessarily occur at the same time.

### Reopened Incidents

If an incident is resolved and later reopened:
- does it count as one incident with multiple response episodes?
- or two linked incidents?
- does total duration include the unimpacted gap?
- is business recovery measured at the first or final recovery?

The metric contract must define this. Preserve first resolved, reopened, and final resolved timestamps.

## 22. Business Impact Metrics and Customer Experience

Operational metrics should not stop at infrastructure. To understand what an incident actually affected, measure:
- number of unique affected users/accounts;
- number of failed business intents/transactions;
- cohort impact duration;
- pending/unknown/duplicate transactions;
- revenue/financial impact from authoritative sources;
- number of support contacts;
- user journey completion rate;
- data integrity/permission violations;
- time until the last cohort recovers.

### Privacy Caution

Use controlled aggregate/cohort IDs. Never put emails, phone numbers, payment details, or raw user IDs into metric labels or public dashboards. High cardinality both makes metrics infrastructure expensive and risks leaking personal data.

### Impact Is Not Just User Count

A single user experiencing a data leak or a duplicate payment charge can be more severe than thousands of errors that automatically recover on retry. Severity must follow policy and impact type, not just volume.

## 23. Operational Metrics Outside Incident Windows

Operational metrics go beyond MTTD/MTTR. Every category still needs start/end boundaries and sources.

| Category | Metric | Start/End or Measurement Approach |
| --- | --- | --- |
| **Availability** | Availability/uptime | Eligible successful time/requests vs. total eligible. |
| **Latency** | p50/p95/p99 | Request start to response/terminal outcome. |
| **Errors** | Error rate | Failed eligible attempts / eligible attempts. |
| **Throughput** | Requests/sec, jobs/min | Count in window divided by duration. |
| **Saturation** | CPU, memory, pool utilization | Sampled gauge by timestamp/window. |
| **Queue** | Oldest message age | Now − occurred/enqueued time of oldest pending item. |
| **Freshness** | Data freshness lag | Ingestion/processing time − event time. |
| **Change** | Change failure rate | Failed/rolled-back changes / total changes per cohort. |
| **Deployment** | Lead time | Commit/ready-for-deploy boundary to production deployment verified. |
| **Restore** | Recovery time | Impact start to service/business recovery per contract. |
| **On-call** | Acknowledgement latency | Alert delivered to acknowledged. |
| **Postmortem** | Time to publish | Resolved to postmortem published/approved. |
| **Action items** | Completion rate/age | Due/created to verified completion. |

Do not force every metric into a duration. Gauges, counters, histograms, and ratios have distinct semantics; each requires its own sampling/aggregation and reset handling.

## 24. Metric Types: Counter, Gauge, Histogram, and Event

| Type | Meaning | Example | Pitfall |
| --- | --- | --- | --- |
| **Counter** | Monotonically increasing over process/series lifetime. | Requests total, errors total. | Resets on process restart; requires rate/increase semantics. |
| **Gauge** | Value at a point in time, can go up or down. | Queue depth, memory used. | Snapshots can miss spikes between scrapes. |
| **Histogram** | Distribution of observations across buckets/count/sum. | Request latency. | Bucket boundaries and aggregation must be consistent. |
| **Summary** | Client-computed quantiles per implementation. | Latency quantiles. | Often cannot be aggregated across replicas. |
| **Event** | Discrete occurrence with timestamp/context. | Incident declared, deploy completed. | Late, duplicate, missing, schema drift. |
| **State transition** | State change with before/after. | Order Pending → Paid. | Event ordering, corrections, concurrent updates. |

### How Do Restarts Affect Metrics?

In-process counters can reset on restart; the backend must handle resets properly. Gauges can disappear when targets stop being scraped. Histograms must be aggregated properly across replicas. Event timelines can have gaps if buffers have not been shipped. When measuring restart-related incidents, check exporter/process restarts to avoid misinterpreting a counter reset as a drop in traffic or errors.

## 25. Dashboards and Incident Timelines

A good dashboard not only displays numbers, it also lets you trace back to events and sources.

### A Dashboard Should Include

- metric name and definition version;
- start/end boundaries;
- unit, aggregation, and time window;
- scope, filters, and cohort;
- data freshness/last update;
- coverage/missing data count;
- source links and event IDs;
- owner and contact;
- annotations for deploys, mitigations, failovers, and severity changes;
- confidence/quality flags where applicable.

### An Incident Timeline Should Record

| Timestamp UTC | Event | Source | Confidence | Actor/Owner | Reference |
| --- | --- | --- | --- | --- | --- |
| 10:02:11 | First impact evidence | SLI backend | Verified | Observability | Event ID |
| 10:03:00 | Alert fired | Alert manager | Verified | Monitor | Alert ID |
| 10:03:05 | Alert delivered | On-call platform | Verified | Routing | Notification ID |
| 10:06:00 | Acknowledged | On-call platform | Verified | Responder | Ack event |
| 10:08:00 | Incident declared | Incident system | Verified | IC | Incident ID |
| 10:18:00 | Mitigation executed | Change audit | Verified | Operator | Change ID |
| 10:22:00 | Mitigation verified | SLI + synthetic | Verified | TL | Query/trace |
| 10:29:00 | Business recovery verified | Business system | Verified | Business Owner | Reconciliation ID |
| 10:35:00 | Resolved | Incident system | Verified | IC | Timeline event |

These milestones are illustrative, not a mandatory order. If a timestamp is estimated or unknown, display that status instead of presenting it as verified.

## 26. Avoiding Metric Gaming and Distorted Behavior

When a metric becomes a target, teams may optimize the number instead of the outcome.

### Anti-Patterns

- Waiting to declare an incident so MTTR starts from a later timestamp.
- Resolving an incident as soon as the API turns green while business backlogs remain.
- Splitting one long incident into several small incidents to reduce duration.
- Failing to declare incidents or lowering severity to stay out of reports.
- Dropping incidents with missing timestamps from the denominator without disclosing coverage.
- Measuring only alert acknowledgement instead of actual response.
- Picking short time windows to hide the tail.
- Using averages to conceal a few very long incidents.
- Labeling failed requests as "customer canceled" to inflate success rates.
- Changing metric definitions mid-period without versioning.

### Safeguards

- Have metric definitions reviewed by Service/SRE/Incident Owners.
- Audit timestamp changes and incident status changes.
- Display coverage, counts, distributions, and cohorts.
- Use balanced metrics: technical, business, customer impact, and quality.
- Never tie individual rewards or penalties directly to a single metric.
- Keep postmortems focused on systems, conditions, and improvement opportunities.

## 27. Data Quality and Confidence Scoring

Not all events have equal reliability. You can use quality flags:

| Flag | Meaning |
| --- | --- |
| **Verified** | Has an auditable timestamp/event ID from an authoritative source. |
| **Corroborated** | Multiple independent sources support the same time window. |
| **Estimated** | Estimated with a defined method and error margin. |
| **Unknown** | Insufficient evidence. |
| **Corrected** | Value edited with actor, reason, and history. |
| **Disputed** | Unresolved conflict between sources. |

You can report the percentage of verified, estimated, and unknown metrics. Do not invent pseudo-precise confidence scores without a defined model. Document reasons for low confidence: sampling gaps, clock uncertainty, customer recollection, missing logs, or manual entry.

## 28. Example Metric Calculations from an Incident

Assume a verified timeline:

| Event | Timestamp |
| --- | --- |
| Last known healthy | 10:00:00 |
| Impact first observed | 10:02:00 |
| Alert fired | 10:03:00 |
| Alert delivered | 10:03:05 |
| Acknowledged | 10:06:00 |
| Incident declared | 10:08:00 |
| Mitigation executed | 10:18:00 |
| Mitigation verified | 10:22:00 |
| Service recovered | 10:25:00 |
| Business recovered | 10:29:00 |
| Incident resolved | 10:35:00 |
| Incident closed | 2 days later |

From these milestones:

- Detection delay from impact observed = 1 minute.
- Alert delivery latency = 5 seconds.
- Acknowledgement latency = 2 minutes 55 seconds.
- Time to mitigate from impact observed = 20 minutes.
- Time to service recovery from impact observed = 23 minutes.
- Time to business recovery from impact observed = 27 minutes.
- Incident response duration from declared to resolved = 27 minutes.
- Time to close from declared to closed is much longer and measures administrative record handling.

If impact actually began before 10:00—or is only known to fall between 10:00 and 10:02—the exact detection delay is unknown. Record the interval/estimate; do not claim 1 minute is an exact detection time.

## 29. Example: Two Different MTTRs, Both Valid

Incident starts at 09:00:
- mitigation verified 09:15;
- service recovered 09:22;
- business recovery verified 10:05;
- incident resolved 10:20.

Possible metrics:
- time to mitigate: 15 minutes;
- time to service restore: 22 minutes;
- time to business recover: 65 minutes;
- incident response duration if declared at 09:08: 72 minutes.

Reporting only "MTTR = 22 minutes" hides the remaining 43 minutes of business recovery. Reporting only "MTTR = 72 minutes" hides the fact that the service was restored much earlier. Use full names and explicit end boundaries to eliminate ambiguity.

## 30. Incidents with Multiple Waves of Impact and Recovery

An incident may have impact drop, recur, and then finally recover. Example:
- 10:00 impact begins;
- 10:20 mitigation reduces errors;
- 10:35 errors recur in one region;
- 10:50 second mitigation;
- 11:10 service recovery;
- 11:30 business recovery.

Metrics may need:
- first impact start;
- first mitigation verified;
- recurrence count/duration;
- final service recovery;
- final business recovery;
- total impacted minutes, computed as the union of impact intervals to avoid double-counting overlaps.

Do not pick the first mitigation as the end of "time to recover" if impact recurred. Preserve event episodes to analyze recurrence.

## 31. Source Hierarchy for Common Metrics

| Metric | Primary Source | Corroborating Source |
| --- | --- | --- |
| Impact start | SLI/business transaction evidence | Synthetic checks, customer reports, logs |
| Detection | Monitor/alert event | Incident timeline |
| Alert delivery | On-call notification audit | Routing logs |
| Acknowledgement | On-call platform ack event | Responder timeline |
| Declaration | Incident system audit | Bridge/timeline |
| Mitigation executed | Change/deployment audit | Operator timeline |
| Mitigation verified | SLI + synthetic/business evidence | Incident timeline |
| Service recovery | SLI/SLO backend | Synthetic checks, service owner |
| Business recovery | Business system/source of truth | Business owner confirmation |
| Resolution | Incident system | IC decision/timeline |
| Closure | Incident system audit | Postmortem workflow |
| Queue completion | Broker/consumer state + business outcomes | Data reconciliation |
| Financial reconciliation | Authoritative ledger/provider | Payments/Finance owner |
| Customer impact | Privacy-safe user/transaction cohort | Support records |

Source hierarchy is a semantic and governance choice, not an absolute ranking. If the primary source fails or is missing, record the fallback source and a quality flag.

## 32. Governance: Who Defines, Who Confirms, and Who Can Edit?

| Role | Responsibility |
| --- | --- |
| **Metric owner** | Defines the question, formula, scope, boundaries, and version. |
| **Source owner** | Ensures event schema, timestamps, retention, and access. |
| **Service/SRE owner** | Confirms SLI/SLO, service boundaries, and operational interpretation. |
| **Incident Manager/IC** | Confirms incident timeline events per process. |
| **Business/Data Owner** | Confirms business start/end and data outcomes. |
| **Observability/Data Engineering** | Pipeline, normalization, deduplication, late events, and quality. |
| **Reviewer** | Reviews metric contracts and definition changes. |
| **Report consumer** | Uses metrics within published scope and limitations. |

Every incident timestamp correction should include:
- old value and new value;
- source/reference;
- reason;
- actor/approver;
- `changed_at`;
- affected metric definition versions.

Never edit historical timestamps directly in the database without an audit trail.

## 33. Sample Metric Catalog for Incident Management

~~~yaml
metrics:
  - id: "incident.time_to_detect.v1"
    name: "Time to detect"
    unit: "minutes"
    grain: "incident"
    start:
      event: "impact_started"
      field: "occurred_at"
      source: "approved SLI/business evidence"
    end:
      event: "detected"
      field: "observed_at"
      source: "monitoring or verified first report"
    formula: "detected_at - impact_started_at"
    population: "production incidents with verified/estimated impact start"
    aggregation: ["median", "p90", "count", "coverage"]
    missing: "keep unknown separate; never substitute zero"
    owner: "SRE"
    timezone: "UTC"

  - id: "incident.time_to_acknowledge.v1"
    name: "Time to acknowledge"
    unit: "seconds"
    grain: "alert"
    start:
      event: "alert_delivered"
      field: "delivered_at"
      source: "on-call platform"
    end:
      event: "acknowledged"
      field: "acknowledged_at"
      source: "on-call platform"
    formula: "acknowledged_at - delivered_at"
    population: "actionable alerts routed to an on-call target"
    aggregation: ["median", "p90", "count"]
    missing: "report undelivered and unacknowledged separately"
    owner: "On-call Operations"
    timezone: "UTC"

  - id: "incident.time_to_business_recovery.v1"
    name: "Time to business recovery"
    unit: "minutes"
    grain: "incident"
    start:
      event: "impact_started"
      field: "occurred_at"
      source: "incident evidence"
    end:
      event: "business_recovered"
      field: "verified_at"
      source: "business owner and reconciliation evidence"
    formula: "business_recovered_at - impact_started_at"
    population: "incidents with defined business impact"
    aggregation: ["median", "p90", "affected_transactions"]
    missing: "retain unresolved/unknown status with owner"
    owner: "Business Operations"
    timezone: "UTC"
~~~

This catalog template can be expanded to fit specific technologies. Never include credentials, raw customer identifiers, or sensitive data in metric definitions.

## 34. Practical Exercises

### Exercise A — Choosing the Start Boundary

The last successful probe was at 10:00, the first failing probe was at 10:01, the alert fired at 10:02, and a customer reported the issue at 10:05. What do you record as impact start?

*Hint:* Impact start lies within 10:00–10:01 if the probe is representative and its cadence is accurate. Alert fired is a detection event; customer report is another detection source. Record the uncertainty instead of asserting an exact start timestamp.

### Exercise B — MTTA or Response Time?

On-call receives a notification at 11:00, opens the dashboard at 11:01, acknowledges at 11:04, and the Incident Commander is paged at 11:06. What metrics exist here?

*Hint:* Notification delivery, first investigation action (if reliably logged), acknowledgement latency, and incident escalation/engagement. Do not merge them.

### Exercise C — Mitigation or Recovery?

Traffic is shifted to another region at 12:10. Error rate drops at 12:13, synthetic checks pass continuously until 12:18, and business transactions stabilize at 12:25. Which end time is used?

*Hint:* 12:10 is mitigation applied; 12:18 may be mitigation/service verification per window; 12:25 is business recovery if confirmed by business evidence.

### Exercise D — Late-Arriving Event

An alert fires at 09:05, but the collector only ingests it at 09:12. Which timestamp is used for detection, and which metric uses ingest time?

*Hint:* Detection uses fired/observed event time; pipeline ingestion lag = ingest time − event time.

### Exercise E — Incident Spanning Months

An incident starts Mar 31 23:50 UTC, service recovers Apr 1 00:20 UTC, and business recovers Apr 1 02:00 UTC. Which month receives the incident count and impact minutes?

*Hint:* The metric contract decides whether incident count follows start, declaration, or resolution month; impact minutes can be allocated across each calendar window. Publish the rule.

### Exercise F — MTTR Drops While Business Outcomes Worsen

A team reduces MTTR from 40 to 15 minutes by resolving incidents as soon as the API is green; backlogs and pending payments grow. Is this an improvement?

*Hint:* You cannot conclude improvement from MTTR alone. Compare service restore with business recovery, pending/unknown counts, duplicates, customer impact, and closure quality.

### Exercise G — 30-Minute Game Day

Assign roles: IC, SRE, On-call, Observability, Business Owner, Data Owner, and Scribe. The facilitator introduces injects:
1. **Minute 0:** Synthetic journeys begin failing, but aggregate error rate remains low.
2. **Minute 4:** Alert firing and ingestion timestamps differ by 90 seconds.
3. **Minute 8:** On-call opens the dashboard without acknowledging.
4. **Minute 12:** Incident is declared; timeline is missing impact start.
5. **Minute 16:** Mitigation command has been executed, but no verification window exists yet.
6. **Minute 20:** Service SLI recovers; business queue still has pending items.
7. **Minute 24:** Two dashboards report different MTTRs due to different end boundaries.
8. **Minute 27:** Business Owner confirms the primary cohort recovered, while a small cohort remains unknown.
9. **Minute 30:** The team must publish metric values, confidence, coverage, definitions, and next actions.

Evaluation: did the team distinguish event time/ingestion time, impact/detection/ack, mitigation/recovery/business recovery, and unknown/estimated states?

## 35. Pre-Publication Checklist for a Metric

### Definition

- [ ] Metric name and question are clear.
- [ ] Grain/population/scope are defined.
- [ ] Start/end boundaries are specific events, not ambiguous.
- [ ] Formula, unit, aggregation, and window are documented.
- [ ] Denominator and exclusions are justified.
- [ ] Metric definition has a version/effective date.

### Data

- [ ] Source of truth for each event/field is specified.
- [ ] Event time and ingestion time are distinguished.
- [ ] UTC/timezone, clock accuracy, and precision are checked.
- [ ] Rules exist for duplicate, late, out-of-order, and missing data.
- [ ] Estimated/unknown/corrected values carry quality flags.
- [ ] Coverage and counts are reported alongside aggregates.

### Interpretation

- [ ] Detected, acknowledged, mitigated, and recovered are not conflated.
- [ ] Service recovery is not confused with business recovery.
- [ ] Mean is accompanied by median/percentiles and distributions where appropriate.
- [ ] Cohort/SEV/service boundaries are compared fairly.
- [ ] Metric limitations and owner are displayed.
- [ ] No single metric is used to evaluate individuals or declare success.

## 36. Common Anti-Patterns

| Mistake | Consequence | Proper Practice |
| --- | --- | --- |
| MTTR without expansion/boundaries. | Different teams calculate differently. | Use full name and metric contract. |
| Using incident declared as impact start. | Ignores impact duration prior to declaration. | Measure impact onset separately. |
| Using command executed as mitigation end. | Assesses mitigation earlier than reality. | Use mitigation verified. |
| Using Pod Ready as business recovery. | Masks backlog/data/transaction failures. | Verify business journeys and reconciliation. |
| Using ingestion time as event time. | Pipeline lag is miscounted as detection delay. | Store both timestamps. |
| Replacing missing timestamps with 0. | Distorts and biases metrics. | Separate unknown/missing and report coverage. |
| Reporting only the mean. | Outliers and tails are hidden. | Median, p90/p95, count, distribution. |
| Not defining the denominator. | Rates cannot be compared. | Document eligible population and exclusions. |
| Mixing alert-level with incident-level. | Wrong grain for counts and durations. | Choose grain before computing. |
| Editing history without audit. | Reports lose explainability. | Correction events and versioned definitions. |
| Looking only at aggregates. | Small cohorts remain broken. | Segment along impact-relevant dimensions. |
| Changing definitions mid-period. | Artificial trends and skewed history. | Version metrics and record effective dates. |

## 37. Postmortems and Improving the Metric System

Postmortems should ask not only "What were MTTD and MTTR?" but also "Which timestamps are reliable, what was not measured, and do the metrics reflect real user experience?"

### Post-Incident Review Questions

1. What evidence established impact start?
2. Was the detection event observed, alert fired, or a customer report?
3. Were alert delivery and acknowledgement merged?
4. Was mitigation applied distinguished from mitigation verified?
5. Do service recovery and business recovery have separate timestamps?
6. Did data sources have clock skew, ingestion lag, sampling, or retention gaps?
7. Were the denominator, grain, and cohort right?
8. Did duplicate/late/out-of-order events distort the timeline?
9. Were missing/estimated timestamps disclosed?
10. Are metric definitions versioned and reviewed by owners?
11. Can the dashboard trace back to evidence/event IDs?
12. Did metrics incentivize declaring or resolving at the wrong time?
13. Are business KPIs/data integrity measures paired with technical SLIs?
14. Do corrective actions have owners, deadlines, and tests?

### Sample Actions

| Finding | Improvement | Verification |
| --- | --- | --- |
| Exact impact start unknown. | Synthetic cadence and business event instrumentation. | Game Day with impact between two probes. |
| Alert ingestion delayed. | Monitor event-to-ingest latency. | Inject collector backlog. |
| MTTA confused with response. | Separate delivered/ack/first action. | On-call flow tabletop. |
| Mitigation time ended too early. | Require verification event/window. | Test mitigation command running without effect. |
| Business recovery missing timestamp. | Business owner verification event. | Payment/queue reconciliation drill. |
| Inconsistent denominator. | Versioned eligible-event definition. | Reconcile dashboard against raw sample. |
| Late/duplicate events skewed timeline. | Event IDs, watermarks, dedupe, and correction audit. | Replay out-of-order events. |
| Metric has no owner. | Metric catalog/RACI. | Quarterly review and sign-off. |

Every action needs an owner, deadline, completion criteria, and retest. Do not blame people for entering timestamps late; improve the event model, automation, source ownership, clock sync, and correction workflow.

## Key Takeaways

**A metric is only trustworthy when its start, end, denominator, scope, and source of truth are clearly defined.** Distinguish impact began, detected, acknowledged, declared, mitigation applied/verified, service recovered, business recovered, resolved, and closed. Store event time separately from observed, ingestion, processing, and report time; normalize to UTC while preserving raw timestamps, and verify clock skew, precision, and timezones. Use the right source for each event: monitoring for SLIs, alert manager for delivery/ack, incident system for declare/resolve, change audit for actions, and business sources of truth for outcomes. Handle late/duplicate/missing/estimated data transparently; report coverage and confidence. Never conflate MTTR Restore with MTTR Resolve, never substitute Pod Ready for business recovery, and never use a single metric to evaluate individuals. **A metric contract with an owner, version, audit trail, and clear interpretation limits enables fair incident reviews, consistent dashboards, and evidence-based operational improvements.**
