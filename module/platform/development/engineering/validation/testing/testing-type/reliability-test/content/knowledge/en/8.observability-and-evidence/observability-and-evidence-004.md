# Recording Timestamps for Fault Injection, Detection, Mitigation, and Recovery

A reliability experiment can only yield trustworthy conclusions when the team knows precisely what happened and when it happened. Recording only a “dependency timeout” log line or the test runner start time makes it hard to determine when users first saw impact, how long monitoring took to detect it, when mitigation took effect, and when the service actually recovered.

Recording timestamps creates an auditable timeline. The timeline connects fault injection actions, observability signals, alerts, operational actions, system state changes, and business outcomes. It supports calculating MTTD, response time, mitigation time, restoration time, RTO/RPO, and post-experiment root cause analysis.

This lesson belongs to the **Observability and Evidence** chapter of the **reliability testing** module. Its objective is to design consistent timestamp recording, distinguish event milestones, synchronize clocks, correlate logs/metrics/traces, and verify evidence before, during, and after an incident.

## 1. Why Is the Timeline Critical Evidence?

A solid timeline answers:

- When did fault injection actually take effect and on which component?
- When did the system start degrading or users start experiencing impact?
- When did monitoring detect anomalies and fire alerts?
- When did the on-call responder acknowledge and begin handling it?
- When did mitigation actions take effect?
- When did failover or restore begin and finish?
- When did the first business journey work again?
- When did SLIs stabilize and data finish reconciling?
- Were there events before or after that logs fail to explain?

Without reliable timestamps, teams can miscalculate recovery time or misattribute root causes. For example, the test runner logs fault start at 10:00, yet the network rule only applies to the target at 10:02. Using 10:00 as impact start without verifying fault activation overstates impact duration. Conversely, using only the alert creation time at 10:04 misses two minutes during which users were already impacted.

Timelines also separate action timestamps from effect timestamps. Sending a failover command at 10:05 does not mean the new replica began serving traffic at 10:05; recovery must be verified via platform events and user journeys.

## 2. Standardizing Timeline Milestones

Before running an experiment, align on names, meanings, and emission sources for each milestone. An incident or experiment may include:

| Milestone | Meaning | Suggested Evidence Source |
|---|---|---|
| experiment_started_at | Operator starts the test run | Test orchestrator |
| fault_requested_at | Tool sends the fault injection request | Fault controller |
| fault_applied_at | Fault actually takes effect on the target | Agent/target acknowledgement, network rule, or platform event |
| impact_started_at | SLI or user journey starts degrading | Synthetic transaction, metric, trace, client observation |
| detected_at | System or human detects anomaly signs | Monitoring event, ticket, or incident record |
| alert_fired_at | Alert is dispatched to paging system | Alert manager |
| acknowledged_at | Responder confirms receipt | On-call platform |
| first_effective_action_at | First remediation action with measurable effect | Deployment, rollback, routing, or operator audit |
| mitigated_at | Impact reduced to defined mitigation criteria | SLI, traffic, and business state |
| recovery_started_at | Failover/restore procedure starts | Orchestrator or recovery log |
| service_restored_at | Critical journey recovers stably | Synthetic transaction and SLI |
| data_reconciled_at | Data reconciliation completes | Audit/reconciliation job |
| experiment_ended_at | Experiment ends and environment is safe | Test orchestrator |
| resolved_at | Long-term fix verified, if tracked to this level | Change record and incident review |

Not every experiment needs every milestone. Record only milestones relevant to the hypothesis, while keeping clear boundaries between milestones used in metric calculations.

### 2.1. Distinguishing Fault Request from Applied Fault

The fault controller may send a command successfully while the target has not received it, the rule has not applied, or test traffic bypasses the affected path. Separate:

- When the fault injection request was sent.
- When the target acknowledged the fault was applied.
- When observational evidence shows faulty behavior actually appearing.

For example, a packet-loss command returns success at 10:00:00, yet the node agent confirms the rule at 10:00:03. The first synthetic request is impacted at 10:00:04. Three milestones answer three distinct questions. Never substitute command dispatch time for fault activation time without verification.

### 2.2. Distinguishing Detected, Alert Fired, and Acknowledged

Detected is when the system or human recognizes an anomaly. Alert fired is when a rule dispatches an alert. Acknowledged is when the on-call responder accepts ownership. These can differ:

- Metric crosses threshold at 10:01.
- Rule fires alert at 10:02.
- On-call acknowledges at 10:04.

Collapsing all three into one timestamp makes it impossible to tell whether delay came from detection, alerting rules, or responder acknowledgment.

### 2.3. Distinguishing Mitigation and Restoration

Mitigation reduces impact without necessarily restoring full service. For example, shifting traffic to healthy replicas drops the error rate from 30% to 3%, yet latency still breaches SLO and backlogs remain unprocessed.

Record `service_restored_at` only when defined recovery criteria are satisfied. Criteria may require successful business journeys, SLIs back within thresholds, stable queues, and zero data discrepancy. Failing to separate these milestones underreports actual impact duration.

## 3. Time Synchronization and Representation

Timestamps are comparable only when sources share explicit time conventions.

### 3.1. Using UTC for Distributed Events

Store absolute timestamps in UTC using ISO 8601 format with the `Z` suffix, for example:

~~~text
2026-12-10T03:14:15.234Z
~~~

Convert to local time in the presentation layer when displaying to regional teams. Never store some sources in UTC and others in local machine time without an offset. Daylight saving transitions, timezone settings, or parsing offset-less strings can corrupt timelines.

Each record should preserve its timezone or normalize at write time. When ingesting external timestamps, retain both raw and normalized values when auditability is required.

### 3.2. Synchronizing Clocks Across Hosts

Servers, container hosts, databases, workers, and observability tools must synchronize clocks using appropriate time synchronization, typically NTP or the platform's time sync service. Monitor:

- Clock offset: deviation from the reference time source.
- Clock drift: rate at which the clock diverges over time.
- Sync status: whether the host is actively synchronized.
- Time source and source reliability.
- Clock jump or large step-adjustment events.

If host A runs 4 seconds ahead of host B, logs can make B appear to call A before A sent the request, creating false causal ordering. Record clock offset metrics and alert when skew exceeds tolerances needed for timeline precision.

Time synchronization does not eliminate all discrepancies. Network delay, buffering, log batching, and timestamps generated across different layers still introduce variance. When precise analysis is needed, record timestamp source and estimated uncertainty.

### 3.3. Wall Clock vs. Monotonic Clock

These two clocks serve different purposes:

- **Wall clock:** represents calendar time such as UTC; suited for correlating events across multiple systems and aligning with incident timelines.
- **Monotonic clock:** only advances forward, immune to system clock adjustments; suited for measuring durations within the same process or host.

To measure duration inside a process, use a monotonic clock rather than subtracting two wall-clock timestamps that could jump. To correlate events across multiple hosts, use synchronized absolute timestamps plus clock sync metadata.

Never compare raw monotonic values across two different hosts because each host has an independent origin. Use synchronized wall-clock timestamps for cross-host timelines while using monotonic durations at the measurement site.

### 3.4. Precision and Resolution

Resolution is the smallest increment a clock or log system can record; accuracy is closeness to true time. Millisecond digits in a timestamp do not imply millisecond accuracy.

Select precision matching the question. Measuring a multi-second failover with minute-level timestamps is inadequate. Ordering two events milliseconds apart requires checking clock offset and logging latency. Document uncertainty or clock offset whenever error bounds could affect conclusions.

## 4. Capturing Timestamps Closest to Event Origin

A solid timeline captures timestamps as close to the event source as possible rather than relying only on when another system received the log.

| Event | Recommended Timestamp Origin | Notes |
|---|---|---|
| Fault requested | Fault controller | Record request ID and target |
| Fault applied | Target agent or platform | Include acknowledgement and rule state |
| Request started | Client or ingress | Include correlation ID and trace context |
| Dependency call started/ended | Calling service | Record timeout, retries, and outcome |
| Alert evaluated/fired | Monitoring/alert manager | Store rule version and threshold |
| Alert acknowledged | On-call system | Record actor or automation identity |
| Failover initiated/completed | Orchestrator, database, or control plane | Separate command from outcome |
| First successful transaction | Synthetic client or business audit | Verify real journey |
| Data reconciliation completed | Reconciliation job | Store record counts and discrepancies |

When an event traverses multiple layers, store multiple timestamps: event occurrence, producer write, collector receipt, and backend storage. This exposes buffering or ingestion delays.

### 4.1. Event Time vs. Ingestion Time

- **Event time:** when the event happened at the source.
- **Ingestion time:** when the collection system received the event.
- **Processing time:** when the system processed or stored the result.

For example, a log is generated at 10:00:02, but the agent loses connectivity and forwards it to the collector at 10:00:20. Using ingestion time as event time causes the team to think the incident happened 18 seconds later.

Store event time and ingestion time separately. In streaming pipelines, explicitly document which time type a measurement or dashboard uses.

## 5. Linking Events via IDs and Trace Context

Timestamps alone cannot link events belonging to a single request or incident. Propagate consistent identifiers:

- **experiment_id:** experiment identifier.
- **run_id:** run identifier.
- **incident_id:** incident or investigated scenario identifier.
- **fault_id:** fault injection identifier.
- **correlation_id:** business flow or related request identifier.
- **trace_id/span_id:** trace and span identifiers in distributed tracing.
- **transaction_id:** business transaction identifier.
- **tenant_id:** test user or data scope identifier.

IDs should propagate across ingress, services, workers, message brokers, and dependencies wherever possible. For asynchronous messages, message headers or metadata must retain correlation/trace context to link producer to consumer.

Do not reuse one ID for every purpose. Run ID links an entire test run; trace ID typically links one trace or request flow; transaction ID links business state. This separation supports filtering without making IDs overly broad or losing traceability.

### 5.1. Traces and Timelines

Distributed traces depict spans and parent-child relationships within a request flow. They pinpoint slow services, dependency timeouts, and where time is spent. However, traces cover only instrumented requests and may be sampled; they do not replace operational or fault injection event timelines.

Combine:

- Traces for request paths and durations.
- Logs for event details and context.
- Metrics for trends, rates, and spread.
- Audit/event records to confirm actions, config changes, and failovers.
- Synthetic/business transactions to verify user experience.

## 6. Recording Timelines Before, During, and After Incidents

### 6.1. Before the Incident

Before injecting faults, record:

- Experiment ID, Run ID, scenario ID, and scenario version.
- Application version, configuration, topology, and dependency list.
- Load, concurrency, dataset/seed, and cache state.
- Baseline SLIs, resource usage, queue depth, and replication lag.
- Clock synchronization status and timestamp source.
- Start time of the steady-state window.
- Initial synthetic transaction results and data invariants.

The baseline establishes what normal looks like. Without a saved baseline, teams struggle to determine when SLIs began degrading or whether they returned to initial levels afterward.

### 6.2. During the Incident

Record each milestone as it occurs rather than reconstructing from memory afterward. Milestones may include:

1. Fault controller sends request.
2. Target confirms fault applied.
3. First metric or synthetic transaction shows impact.
4. Monitoring detects and sends alert.
5. On-call acknowledges.
6. First response action taken.
7. Mitigation takes effect.
8. Failover or restore begins and finishes.
9. First business journey succeeds again.

If a timestamp must be estimated retrospectively, mark it clearly as `estimated` and document the derivation method. Never present estimated times as exact facts.

### 6.3. After the Incident

Record:

- When the fault was removed and target recovery confirmed.
- When backlogs started shrinking and returned within thresholds.
- When replication lag or replica state met targets.
- When data reconciliation finished.
- When user journeys recovered and remained stable.
- When environment cleanup and safety checks completed.
- Any metrics still differing from baseline and unfinished post-check tasks.

A single successful synthetic request is only an initial recovery sign. Define a stability window, such as SLIs staying within thresholds continuously over a set interval with pending transactions reconciled.

## 7. Calculating Durations from the Timeline

Once milestones are defined, calculate durations using consistent event pairs and conventions across all runs.

| Metric | Calculation | Meaning |
|---|---|---|
| Fault activation delay | fault_applied_at − fault_requested_at | Delay from request until fault takes effect |
| Time to impact | impact_started_at − fault_applied_at | Time from fault until impact is observed |
| Single-run MTTD | detected_at − impact_started_at | Detection time |
| Single-run MTTA | acknowledged_at − alert_fired_at | Alert acknowledgement time |
| First response time | first_effective_action_at − detected_at | Time until effective action |
| Time to mitigate | mitigated_at − impact_started_at | Time until mitigation |
| Time to restore | service_restored_at − impact_started_at | Time until stable service restoration |
| Data reconciliation time | data_reconciled_at − recovery_started_at | Time to complete data reconciliation |

Acronyms like MTTD, MTTA, and MTTR vary across organizations. Reports must explicitly state start and end milestones, especially for MTTR which can mean repair, restore, recover, or resolve.

### 7.1. Timeline Example

Suppose a dependency receives an injected timeout and milestones are recorded as follows:

| Event | UTC Timestamp | Elapsed Since Impact |
|---|---|---:|
| Fault requested | 03:00:00 | — |
| Fault applied | 03:00:02 | — |
| Impact started | 03:00:04 | 0 seconds |
| Detected | 03:00:09 | 5 seconds |
| Alert fired | 03:00:10 | 6 seconds |
| Acknowledged | 03:00:14 | 10 seconds |
| First effective action | 03:00:18 | 14 seconds |
| Mitigated | 03:00:30 | 26 seconds |
| Recovery started | 03:00:32 | 28 seconds |
| Service restored | 03:00:50 | 46 seconds |
| Data reconciled | 03:01:05 | 61 seconds |

From these milestones:

- Time to impact = 2 seconds.
- MTTD = 5 seconds.
- MTTA = 4 seconds.
- First response time = 9 seconds.
- Time to mitigate = 26 seconds.
- Time to restore = 46 seconds.
- Reconciliation finished 33 seconds after recovery started.

This example shows that a service can be mitigated before full restoration, and data may require additional reconciliation time after users regain functionality.

## 8. Verifying RTO and RPO with Timestamps and Data

**RTO (Recovery Time Objective)** is the maximum disruption duration acceptable to the business. During testing, define the start milestone—typically impact start or declared disaster time per plan. The end milestone must be stable restoration of the business journey, not merely infrastructure startup.

**RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically expressed as the time window of pre-incident data that may not be recoverable. RPO cannot be verified by restore time alone; pre- and post-recovery data must be compared.

Example:

- Incident impact began at 03:00:00 UTC.
- Business journey stably recovered at 03:08:00 UTC.
- Last recoverable pre-incident transaction was recorded at 02:58:30 UTC.
- Latest confirmed pre-incident transaction occurred at 02:59:40 UTC.

Actual RTO under the impact-to-restore definition is 8 minutes. The gap between the last confirmed transaction and the recovered data point is 70 seconds; compare this against the organization's RPO definition and what counts as committed data. Do not treat backup job timestamps as actual RPO without inspecting recovered data.

RPO evidence should include transaction IDs, commit timestamps, database logs/LSNs, replication offsets, or message offsets suited to the architecture. Check for lost, duplicated, and out-of-order data.

## 9. Ensuring Timestamp Quality and Handling Skew

A timeline can be wrong even when every system writes logs. Common errors:

- Hosts lack synchronized clocks.
- Containers use a different timezone than the host or log timestamps without offsets.
- Collectors receive logs late while dashboards plot ingestion time.
- Timestamps are truncated to seconds when millisecond precision is needed.
- Clock adjustments make wall clocks jump backward or forward abruptly.
- One system logs operation start time while another logs completion time.
- Events are resent multiple times without an event ID to detect duplicates.
- Logs omit correlation IDs or Run IDs, causing mismatched event joins.

Countermeasures:

1. Synchronize clocks and monitor clock offset.
2. Store UTC timestamps alongside emission origin.
3. Separate event time, ingestion time, and processing time.
4. Use monotonic clocks for internal durations where appropriate.
5. Record resolution and estimated uncertainty if conclusions depend on it.
6. Use event IDs to deduplicate events.
7. Flag exact vs. estimated timestamps explicitly.
8. Do not infer causality solely from timestamp order when clock skew exceeds event spacing.

If two events occur 2 ms apart while clock offset between two hosts can reach 10 ms, you cannot determine which happened first from wall-clock timestamps alone. Use trace parent/child links, acknowledgements, or system-emitted causal metadata.

## 10. Designing Event Records and Incident Timelines

An event record should follow a stable schema for filtering, aggregation, and correlation:

- Unique Event ID.
- Experiment ID, Run ID, and Incident ID.
- Event name/type.
- Event time UTC.
- Ingestion time if available.
- Source service/host/region.
- Actor or component generating the event.
- Target and fault ID if relevant.
- Correlation ID, trace ID, transaction ID.
- Severity and status.
- Metadata needed to interpret the event.
- Timestamp quality or estimated flag.

Example event manifest:

~~~yaml
experiment_id: REL-OBS-TIMELINE-004
run_id: REL-OBS-TIMELINE-004-R01
incident_id: INC-REL-004-R01
events:
  - event_id: evt-001
    name: fault_requested
    event_time_utc: "2026-12-10T03:00:00.000Z"
    source: fault-controller
    fault_id: fault-004
  - event_id: evt-002
    name: fault_applied
    event_time_utc: "2026-12-10T03:00:02.000Z"
    source: target-agent
    fault_id: fault-004
  - event_id: evt-003
    name: impact_started
    event_time_utc: "2026-12-10T03:00:04.000Z"
    source: synthetic-check
    correlation_id: checkout-probe-018
  - event_id: evt-004
    name: alert_fired
    event_time_utc: "2026-12-10T03:00:10.000Z"
    source: alert-manager
    incident_id: INC-REL-004-R01
  - event_id: evt-005
    name: service_restored
    event_time_utc: "2026-12-10T03:00:50.000Z"
    source: business-probe
    incident_id: INC-REL-004-R01
timestamp_policy:
  timezone: UTC
  event_time_required: true
  ingestion_time_recorded: true
  clock_sync_source: approved-time-service
  estimated_events_must_be_marked: true
evidence:
  metrics: metrics/run-R01
  logs: logs/run-R01
  traces: traces/run-R01
  reconciliation: audit/run-R01
~~~

This event record illustrates structure. Field names and formats may vary by platform, but the semantics of event time, origin, IDs, and timestamp quality must remain clear.

## 11. Presenting Timelines for Investigation and Review

Timelines should combine chronological order with linked evidence. Present as a table or diagram:

~~~mermaid
flowchart TD
    A[Steady baseline] --> B[Fault requested]
    B --> C[Target confirms fault]
    C --> D[Impact starts]
    D --> E[Monitoring detects]
    E --> F[Alert fired and acknowledged]
    F --> G[Response action]
    G --> H[Mitigation]
    H --> I[Failover or restore]
    I --> J[Journey stably recovers]
    J --> K[Reconcile data and archive evidence]
~~~

The diagram shows a high-level sequence. In practice, events may run in parallel or repeat; detailed timelines must show branches, retries, duplicate alerts, and failed recovery attempts.

During review, allow readers to jump from any milestone to its source evidence: metrics around that timestamp, logs with matching correlation IDs, related traces, deployment events, or operator audits. Every conclusion must trace back to source data.

## 12. Evidence to Store Alongside the Timeline

Do not store timestamps alone. Each key milestone requires supporting evidence:

| Milestone to Prove | Evidence |
|---|---|
| Fault took effect | Fault controller response, target acknowledgement, platform/network event |
| Impact started | Synthetic transaction, client errors, SLI breach, traces |
| Detected | Alert evaluation, monitoring event, incident record |
| Acknowledged | On-call acknowledgement and actor |
| Remediation action | Deployment/rollback event, routing change, operator audit |
| Mitigated | Metrics and business transactions post-mitigation |
| Failover/restore | Orchestrator/database event, replica state, recovery logs |
| Service restored | Synthetic journey, request success, latency across stable window |
| Data recovered | Reconciliation report, transaction audit, checkpoint/offset |
| Experiment ended safely | Fault rule removed, cleanup record, final health check |

Archive configuration, script versions, load profiles, and environment conditions alongside the timeline. With only a dashboard screenshot, others cannot tell which run was filtered or whether dashboard queries changed afterward.

Evidence needs retention matching review needs. Do not place secrets, tokens, or unnecessary personal data in logs or manifests.

## 13. Common Mistakes

- **Using `fault_requested_at` as impact start:** sending a command does not prove the target was impacted.
- **Collapsing detected, alert fired, and acknowledged:** hides whether delays sit in monitoring or on-call workflows.
- **Using ingestion time instead of event time:** delayed logs skew the timeline.
- **Comparing timestamps from unsynchronized hosts:** event order can invert.
- **Using wall clocks for internal durations when clocks can adjust:** durations can become negative or skewed.
- **Treating green health checks as service restored:** business journeys and data may remain unrecovered.
- **Failing to separate mitigation from restoration:** understates actual impact duration.
- **Omitting Run ID/correlation ID:** metrics, logs, traces, and transactions cannot link to the right experiment.
- **Recording retrospective timestamps without marking `estimated`:** overstates precision.
- **Keeping only start and end milestones:** loses detection, response, failover, and reconciliation intervals.
- **Omitting RPO data:** cannot prove actual data loss levels.
- **Relying on a single source:** alerts or dashboards can fail; cross-check independent sources for critical events.

## 14. Timestamp and Evidence Recording Checklist

- [ ] Fault requested, fault applied, and impact started are defined separately.
- [ ] Detected, alert fired, acknowledged, and first effective action are distinguished.
- [ ] Mitigated, service restored, and data reconciled are separated.
- [ ] All timestamps use UTC or explicit timezone/offset.
- [ ] Related hosts and tools are time-synchronized; clock offset is monitored.
- [ ] Event time and ingestion time are stored separately when needed.
- [ ] Internal durations use monotonic clocks where appropriate.
- [ ] Events include Experiment ID, Run ID, Incident ID, and required correlation IDs.
- [ ] Timestamp origin and precision level are documented.
- [ ] Estimated timestamps are flagged with their derivation method.
- [ ] Timeline links metrics, logs, traces, audits, and synthetic transactions.
- [ ] RTO is measured until business journeys stably recover.
- [ ] RPO is verified via data, transactions, or checkpoints.
- [ ] Evidence is archived before cleanup with proper retention.
- [ ] Conclusions state limitations, error bounds, and undetermined intervals.

## 15. Summary

Reliability timelines must separately record fault injection request, fault activation, impact start, detection, alerting, acknowledgment, remediation action, mitigation, failover, restoration, and data reconciliation. These milestones support calculating detection, response, mitigation, and restoration times as well as verifying RTO/RPO.

Store UTC timestamps from emission origins, synchronize clocks, distinguish wall clocks from monotonic clocks and event time from ingestion time. Link all events via Experiment ID, Run ID, Incident ID, correlation IDs, and trace context. A credible conclusion must trace from the timeline back to metrics, logs, traces, audits, and business evidence; if timestamps are estimated or sources carry error margins, explicitly state those limitations.
