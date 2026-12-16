# Timeline from Pre-Incident to Post-Recovery

A reliability test report must show what state the system was in before the incident, when the incident started, who or which component detected it, in what order mitigation actions occurred, when the service recovered, and how data was verified. Recording only start and end timestamps fails to explain outage duration, detection delay, user impact, failover duration, or which data requires reconciliation.

A timeline connects events from pre-incident through post-recovery into an auditable sequence. A good timeline combines logs, metrics, traces, audit events, deployment records, business data, and operator notes. Each milestone must have a source, timestamp, subject, meaning, and confidence level. Undetermined timestamps must be marked as estimates or time ranges rather than presented as exact facts.

In reliability testing, the timeline helps evaluate SLIs/SLOs, detection and recovery times, RTO/RPO, failover sequencing, backlogs, data consistency, and runbook effectiveness. This lesson guides how to construct an end-to-end timeline across the incident lifecycle, synchronize clocks, link evidence, and translate the timeline into actionable conclusions.

## 1. What Questions Does a Timeline Answer?

A timeline serves at least five purposes:

1. **Reconstructing events:** what happened, in which component, and in what order.
2. **Measuring impact:** when users began experiencing errors, how long the impact lasted, and which scope was affected.
3. **Evaluating response:** how long detection, acknowledgement, mitigation, failover, and recovery took.
4. **Verifying data:** which transactions were confirmed, which had unknown outcomes, and which data needs replay or reconciliation.
5. **Deriving improvements:** which milestone was slow, which step lacked evidence, which alert was ineffective, and which runbook needs updating.

A timeline is not merely a list of logs sorted by timestamp. It is an event model with causality and context. Two logs with nearby timestamps are not necessarily related; an event logged late may describe something that occurred earlier. You must distinguish when an event actually happened from when the system recorded it or when an operator became aware of it.

## 2. Phases of the Timeline

A report should cover the following phases:

| Phase | Scope | Key Questions |
|---|---|---|
| Pre-incident | Baseline and initial conditions | How healthy was the system, what version was running, and what were the load and backlog? |
| Trigger / Onset | Fault or failure condition appears | Which component changed first, at what time, and what evidence confirms it? |
| Detection | Alert, probe, or user notices the issue | When did the system detect it, and when did the on-call engineer receive the signal? |
| Confirmation & Triage | Triage and scope identification | Which failure was confirmed, and which services or data were affected? |
| Mitigation | Throttling, rollback, failover, feature disable | Which action reduced impact and what risks did it carry? |
| Technical Recovery | Process, node, dependency, or data resumes operating | Which components are ready, and which still have lag? |
| Service Verification | Smoke tests and SLIs | Can users complete business flows? |
| Post-Recovery Reconciliation | Backlogs, transactions, data, and side effects | Are there missing, duplicate, stale, or undetermined states? |
| Stability Monitoring | Post-recovery observation window | Do SLIs remain stable, does the backlog decrease, and do errors recur? |

Do not end the timeline when a process restarts or a node returns to healthy. Technical recovery, service recovery, and completion of data reconciliation are distinct milestones.

## 3. Establishing Pre-Incident Milestones

### 3.1. Baseline

The baseline describes normal state immediately before the fault. Record:

- Application version, configuration, feature flags, and most recent deployment.
- Topology, replica counts, leader, and serving regions.
- Request rate, success rate, error rate, and p50/p95/p99 latency.
- CPU, memory, file descriptors, connection pools, and worker utilization.
- Queue depth, oldest message age, consumer lag, and running jobs.
- Database health, replication lag, commit rate, and connection count.
- Dependency health, timeouts, retries, and circuit breaker state.
- Confirmed transactions or canary records prior to the experiment.

The baseline must cover enough time to capture normal variation. A single point-in-time metric snapshot may miss batch cycles, traffic peaks, or periodic tasks.

### 3.2. Experiment Reference Milestones

In planned fault injection, explicitly record:

- Preparation start time.
- Fault configuration time.
- Actual fault activation time.
- Fault removal time.
- Person or system controlling the experiment.
- Experiment ID and impact scope.

The moment a start button is pressed is not necessarily when the error begins taking effect. For instance, a network rule may be applied beforehand but only affect traffic when the next request traverses that path.

### 3.3. Pre-Fault Conditions

State whether the system was ready for testing: healthy replicas, baseline queue levels, generated test data, functioning telemetry, configured stop conditions, and available rollback paths. If the baseline was already abnormal, flag it because results may not isolate the fault under test.

## 4. Distinguishing Timestamps During the Incident Phase

Frequently conflated milestones:

- **Fault start:** the fault condition begins to exist.
- **Impact start:** users or workloads begin experiencing effects.
- **Detection time:** the system or human detects the signal.
- **Acknowledgement time:** the responsible person acknowledges the alert.
- **Triage start:** triage and investigation begin.
- **Mitigation start:** mitigation action begins.
- **Mitigation effective:** impact measurably decreases.
- **Technical recovery:** the technical component resumes functioning.
- **Service recovery:** the business flow meets service criteria.
- **Data recovery complete:** in-scope data and backlogs are reconciled.
- **Stable recovery:** SLIs remain within thresholds across the confirmation window.

For example, a database replica may be promoted at 10:12, the API may reach readiness at 10:14, yet order creation requests only succeed stably starting at 10:19, and reconciliation completes at 10:42. If the report says “recovered at 10:12,” recovery time is underestimated.

## 5. Time Synchronization and Timestamp Reliability

### 5.1. Clock Skew

Machines in a system can have skewed clocks. If node A is 800 ms ahead of node B, B's logs may bear an earlier timestamp even though the event actually happened later. Sorting logs by wall-clock timestamps without accounting for clock skew can produce an incorrect sequence.

Record:

- Time synchronization source and sync status.
- Estimated skew across nodes or regions.
- Original timestamp and timezone.
- Timestamp precision/resolution.
- Log collection time if different from event time.

NTP/PTP can reduce skew, but you should not assume all nodes are always perfectly synchronized. When proving ordering within a single process, use a monotonic clock or internal sequence rather than relying solely on the wall clock.

### 5.2. Wall Clock vs. Monotonic Clock

A wall clock represents calendar date and time, suitable for correlating systems, operators, and deployment schedules. It can jump due to time synchronization adjustments or configuration changes.

A monotonic clock is used strictly to measure intervals within the same execution environment; it does not share a calendar epoch across different machines. It is useful for measuring durations unaffected by system clock adjustments.

In a report, you may record all of:

- UTC timestamps to correlate across systems.
- Durations measured via monotonic clock for latency and processing time.
- Sequence numbers, log offsets, or trace spans to infer ordering when clocks diverge.

Do not directly compare monotonic values across two different hosts without a correlation mechanism.

### 5.3. Standardizing Timezone and Format

Normalize the timeline to UTC to avoid confusion when regions use different timezones. Local time can be shown in parentheses if helpful for on-call staff. Always state the timezone, date-time format, and precision explicitly.

Do not mix timezone-aware timestamps with naive timestamps. If a source only provides local time, record the inferred timezone from the source's configuration and the confidence level of the conversion.

## 6. Event Time, Observation Time, and Report Time

An event can have three distinct timestamps:

1. **Event time:** when the event occurred according to its originating source.
2. **Observation/ingestion time:** when the collector, monitoring, or logging system received the event.
3. **Report time:** when the analyst added the event to the timeline or confirmed its meaning.

For example, an alert may fire at 10:05 while the metric began breaching its threshold at 10:02. If a collector is delayed, alert arrival is not impact start. An on-call engineer may log the incident at 10:08 even though the alert was sent earlier.

Store these fields separately rather than collapsing them into one timestamp. When event time is unknown, use observation time and note clearly that it is the observation time, not the occurrence time.

## 7. Structure of an Auditable Timeline

Each event should include at minimum:

| Field | Content |
|---|---|
| Event ID | Unique identifier for the timeline row |
| Timestamp | Normalized timestamp, typically UTC |
| Time type | Event time, observation time, or estimate |
| Relative time | Offset from fault start or reference milestone |
| Component | Service, node, region, database, broker, or actor |
| Event | Short, concrete description |
| State before/after | Prior and resulting states if applicable |
| Evidence | Log, metric, trace, audit record, command output, or ticket |
| Correlation | Request ID, trace ID, workflow ID, transaction ID, or experiment ID |
| Confidence | Confirmed, estimated, inferred, or unknown |
| Impact | Impact on users, data, SLIs, or backlog |
| Owner/action | Person or system executing the next step |

A good timeline does not dump every log line into the main report. Select events that explain state transitions and decisions; keep links to detailed logs/traces so readers can inspect deeper.

## 8. Distinguishing Confirmed, Estimated, and Inferred Events

Not every milestone has direct evidence.

- **Confirmed:** a reliable source explicitly records the event, such as a transaction commit record or audit event.
- **Estimated:** the timestamp falls between two probes or is estimated from metrics.
- **Inferred:** deduced from multiple pieces of evidence, e.g., a node lost connectivity before an alert fired.
- **Unknown:** insufficient evidence to determine.

For example, a synthetic probe succeeded at 10:00 and failed at 10:01. Impact start lies within this interval; do not assert an exact time like 10:00:30 without additional data.

If a node's logs are lost during an outage, broker offsets, database log sequences, and caller traces can reconstruct a time range. Mark the conclusion as inferred and cite the supporting sources.

## 9. Linking the Timeline to SLIs/SLOs

The timeline shows when SLIs changed and how long the change lasted. SLIs commonly plotted on the same axis include:

- Request success rate.
- Error rate by error type and endpoint.
- p50/p95/p99 latency.
- Availability or synthetic probe success rate.
- Queue age and consumer lag.
- Data or read-model freshness.
- Workflow completion rate.
- Replication lag.
- Rate of transactions requiring reconciliation.

### 9.1. Impact Window

The impact window is the duration during which users or business operations are affected. It may include sub-phases:

- Degraded but not yet breaching SLO.
- Partial SLO breach.
- Loss of ability to serve core functionality.
- Partial recovery.
- Returning within SLO while backlogs or unreconciled data remain.

Do not lump everything into a single “downtime” interval if severity changes over time. A service might still respond to requests while payment operations fail; technical availability and business success rate will differ.

### 9.2. Error Budget

If the module uses an error budget, the timeline should show the duration and error rate consuming that budget. Use the proper SLO window and denominator. A short error spike during peak traffic can affect more requests than a longer outage during low-traffic hours.

### 9.3. Do Not Infer SLO Compliance from a Single Probe

One successful probe does not prove all users have recovered. Combine metrics from real traffic, synthetic checks, business flows, and relevant regions/tenants. If traffic volume is low, state the sample size and the limits of the conclusion.

## 10. Measuring MTTD, MTTA, MTTR, and Component Intervals

Time metrics can be defined differently across organizations. The report must state the formulas and exact start/end milestones.

| Metric | Possible Definition | Milestones to Record |
|---|---|---|
| MTTD | Mean time from impact/fault to detection | Impact start and detection |
| MTTA | Time from alert to acknowledgement by the responsible party | Alert sent/received and acknowledged |
| Time to triage | Time from acknowledgement to initial scope/cause classification | Acknowledged and triage decision |
| Time to mitigate | Time from impact or detection until impact decreases | Impact/detection and mitigation effective |
| MTTR | Mean time to recover per the chosen definition | Start and recovery milestone |
| RTO | Target recovery time objective | Start milestone and service recovery criteria |
| RPO | Maximum acceptable data loss | Recovery point and confirmed transactions |

MTTR may refer to repair, restore, or resolve time. Do not compare MTTR across two reports if definitions differ. Record component durations rather than only one aggregate number.

## 11. Timeline for Failover and Data Recovery

Failover involves multiple milestones:

1. Primary stops responding or becomes isolated.
2. Health checks or quorum detect the state.
3. Decision to promote or shift traffic is made.
4. Fencing prevents the old primary from writing if required by the architecture.
5. New replica is promoted or backup dependency is selected.
6. Routing, connection pools, and client discovery update.
7. Read/write smoke tests pass.
8. SLIs return to target.
9. Old replica catches up or is rebuilt.
10. Ambiguous data and workflows are reconciled.

Do not treat the moment of leader election as failover completion. Clients may still call the old endpoint, connection pools may hold stale connections, or the new replica may not yet have full data.

### 11.1. RPO from Confirmed Transactions

Record transactions with clear IDs and ordering before the fault. After recovery:

- Identify the last transaction confirmed to the client.
- Check whether that transaction exists in the authoritative datastore.
- List confirmed transactions that are missing.
- Distinguish timed-out requests from confirmed requests.
- Check related events and side effects.

A backup timestamp is only part of the evidence. RPO must be reconciled against actual data and acknowledgment semantics.

### 11.2. RTO to the Service-Serving Milestone

Measure separately:

- Time to detect.
- Time to decide failover.
- Time to promote.
- Time to update routing.
- Application startup time.
- Readiness time.
- Smoke test and business validation time.
- Time for SLIs to stabilize.

Choose the end milestone per the agreed RTO definition. If RTO requires the service to serve core flows, do not stop the clock when the process merely starts.

## 12. Illustrative Timeline Example

Suppose an order service has a primary database and one replica. The test creates a network partition rendering the primary unreachable. The timestamps below are illustrative examples showing presentation format.

| UTC | Relative | Event | Evidence | Confidence |
|---|---:|---|---|---|
| 09:55:00 | T-5m | Baseline SLIs stable, queues low | Dashboard and probes | Confirmed |
| 10:00:00 | T0 | Network partition fault activated | Experiment controller | Confirmed |
| 10:00:18 | T+18s | Request timeouts begin rising | Gateway metrics and traces | Confirmed |
| 10:01:00 | T+1m | Availability alert fires | Alert event | Confirmed |
| 10:02:10 | T+2m10s | On-call acknowledges | Incident record | Confirmed |
| 10:04:00 | T+4m | Primary confirmed disconnected from quorum | Cluster logs | Confirmed |
| 10:06:00 | T+6m | Replica promoted per runbook | Operator audit and DB logs | Confirmed |
| 10:08:30 | T+8m30s | API readiness achieved | Health probe | Confirmed |
| 10:10:00 | T+10m | Test order create/read smoke test succeeds | Test run and transaction ID | Confirmed |
| 10:13:00 | T+13m | Success rate and p99 return to SLO | SLI dashboard | Confirmed |
| 10:22:00 | T+22m | Old replica catches up on logs | Replication metrics | Confirmed |
| 10:28:00 | T+28m | Reconciliation completed | Reconciliation report | Confirmed |
| 10:35:00 | T+35m | Stability window ends | SLIs and synthetic probes | Confirmed |

In this example, impact began around 10:00:18; the alert fired at 10:01; on-call acknowledged at 10:02:10; API readiness was reached at 10:08:30; the business flow was verified at 10:10; SLIs met target at 10:13; data reconciliation finished at 10:28. RTO must use the milestone defined in the recovery contract, while data recovery completion is a separate milestone.

## 13. Collecting Evidence from Multiple Sources

Commonly used sources:

| Source | Evidence | Limitations to Note |
|---|---|---|
| Application logs | Errors, state transitions, requests, and dependency calls | Logs may be lost when a process is killed |
| Distributed traces | Request path, span durations, and per-service errors | Sampling may drop important requests |
| Metrics | SLIs, latency, queues, resources, and replication lag | Aggregation can hide outliers |
| Audit logs | Who made changes, deployments, failovers, or access changes | May record receipt time rather than effect time |
| Database logs | Commits, rollbacks, sequences, and replication | Requires understanding engine semantics |
| Broker logs | Offsets, deliveries, acks, and consumer groups | May not reflect final business side effects |
| Orchestrator events | Restarts, evictions, readiness, and scheduling | Event retention may be short |
| Deployment system | Versions, rollouts, rollbacks, and configs | Does not prove the app is serving requests |
| Synthetic probes | Simulated user perspective | Represents only tested routes, regions, and accounts |
| Business ledger | Transactions and business states | Must reconcile against authoritative systems |
| Operator notes | Manual decisions and actions | May be recorded late or lack exact timestamps |

Each source should include system name, scope, timezone, resolution, and retrieval method. Preserve original data or immutable references so reviewers can verify independently.

## 14. Correlation and Causality

Cross-service timelines need to link events via:

- Trace ID and span ID.
- Request/correlation ID.
- Workflow ID and business key.
- Transaction ID and idempotency key.
- Message/event ID and partition/offset.
- Node, pod, process, and deployment ID.
- Experiment ID or incident ID.

A correlation ID helps locate related events, but does not by itself prove causality. One request may trigger multiple events; one event may be reprocessed; multiple requests may share a business key.

To infer causality, combine parent-child traces, sequence numbers, log positions, state transitions, and commit evidence. When two events are only known to occur close in time, record them as temporally correlated rather than concluding the first caused the second.

## 15. Data Gaps and Events Without Timestamps

During real incidents, log collectors, nodes, or networks may be affected. Timelines can contain gaps.

When data is missing:

1. Clearly state the time window lacking telemetry.
2. List alternative sources checked.
3. Identify preceding and succeeding milestones that have evidence.
4. Present the plausible time interval rather than inventing a falsely precise timestamp.
5. State the confidence level and assumptions.
6. Specify observability improvements if gaps hindered conclusions.

Do not fabricate events to fill gaps. If an exact timestamp cannot be determined, write “between A and B” and explain why.

## 16. Timeline and Operator Decisions

The timeline must capture both decisions and outcomes:

- Who decided to roll back, fail over, or disable a feature.
- Which evidence supported the decision.
- When the action started and finished.
- Whether approvals or safety checks occurred.
- What measurable effect followed the action.
- Whether side effects or new risks emerged.

Distinguish proposed actions, started actions, and completed actions. Opening a ticket does not mean mitigation happened. Issuing a command does not mean the system successfully applied it.

Timeline evaluation focuses on the system, processes, and information available at decision time. Do not use hindsight after the incident to assign personal blame to operators.

## 17. Translating the Timeline into SLO and Recovery Evaluations

After constructing the timeline, compute durations:

| Duration | General Formula | Meaning |
|---|---|---|
| Detection delay | Detection - impact start | How long the system took to detect impact |
| Acknowledgement delay | Acknowledge - alert time | How long the alert took to be acknowledged |
| Triage duration | Triage decision - acknowledge | Time spent triaging and scoping |
| Mitigation duration | Mitigation effective - mitigation start | Time for mitigation action to take effect |
| Technical recovery | Technical recovery - impact start | Time until technical components resume functioning |
| Service recovery | SLI recovery - impact start | Time until service meets serving criteria |
| Data reconciliation | Reconciliation complete - technical recovery | Time spent reconciling after technical recovery |
| Stability window | Stable recovery - SLI recovery | Duration confirming system stability |

If a milestone is an estimate, any duration calculated from it must carry the corresponding confidence level. Do not report minutes down to the second when the underlying source only has one-minute resolution.

### 17.1. Windowed SLO Evaluation

Plot SLIs on the same timeline as events. Identify:

- When SLIs began degrading.
- When SLO thresholds were breached.
- When SLIs returned within thresholds.
- Whether degradation recurred during the stability window.
- Whether backlogs or data freshness still violated bounds.

One endpoint may recover early while a secondary workflow continues failing. The report must specify the measured SLO scope and any unverified functions.

### 17.2. RTO and RPO

Place target RTO/RPO alongside actual results. For RTO, state the service recovery criteria. For RPO, list confirmed transactions, surviving transactions, missing transactions, and unknown states.

Do not conclude RPO equals 0 merely because a sample query showed no missing records. Identify the set of transactions confirmed prior to the incident and reconcile fully within the test scope.

## 18. Timeline Quality and Presentation

An easily reviewable timeline should:

- Sort in UTC and display relative time.
- Group by phases or component swimlanes.
- Describe events using concrete verbs.
- Separate event time and observation time where needed.
- Attach sources and confidence levels to key milestones.
- Mark the impact window and recovery milestones.
- Explicitly note estimated milestones, gaps, and assumptions.
- Avoid mixing every detailed log into the main table.
- Include links to underlying evidence.

Swimlanes can display parallel component activity:

| Time | Client/API | Database | Broker/Worker | Operations |
|---|---|---|---|---|
| T0 | Request timeouts | Primary loses connectivity | Consumer lag rises | Fault activated |
| T1 | Error rate rises | Quorum lost | Messages queued | Alert fires |
| T2 | Traffic throttled | Replica promoted | Consumers paused | Failover confirmed |
| T3 | Smoke test succeeds | Read/write restored | Workers resumed | Controlled traffic reopened |
| T4 | SLIs stable | Replica caught up | Backlog drained | Reconciliation complete |

Swimlanes reveal concurrent activities, preventing the misconception that every step occurs sequentially. If two steps overlap, record their actual intervals rather than forcing an unsupported sequential order.

## 19. Workflow for Building a Timeline After a Test

**Step 1 — Define questions and scope.** Select services, dependencies, failure domains, business flows, SLIs/SLOs, and RTO/RPO targets.

**Step 2 — Capture baseline.** Record versions, topology, traffic, resources, queues, replica lag, and canary transactions before the fault.

**Step 3 — Record test milestones.** Store experiment ID, fault start, fault removal, and applied configuration.

**Step 4 — Collect automated events.** Pull logs, metrics, traces, audit, orchestrator, database, and broker events across the pre/post-incident window.

**Step 5 — Capture operational decisions.** Record alerts, acknowledgements, triage, mitigations, failovers, and rollbacks with evidence.

**Step 6 — Normalize timestamps.** Convert timestamps to UTC, record clock skew, event time, observation time, and resolution.

**Step 7 — Correlate events.** Use trace IDs, request IDs, transaction IDs, workflow IDs, node IDs, and sequences.

**Step 8 — Classify confidence.** Tag milestones as confirmed, estimated, inferred, or unknown.

**Step 9 — Reconcile data.** Verify confirmed transactions, messages, backlogs, replication, and side effects.

**Step 10 — Compute durations and conclude.** Measure detection, mitigation, service recovery, RTO/RPO, and stability window.

**Step 11 — Independent review.** Have someone else trace the sources and verify key milestones.

## 20. Common Timeline Mistakes

- **Using only alert timestamps:** impact may begin before the alert fires.
- **Treating log ingestion time as event time:** collectors or buffers can delay logs.
- **Ignoring clock skew:** event ordering across nodes may be inverted.
- **Mixing timezones:** readers misinterpret intervals or ordering.
- **Stopping at process startup:** ignoring readiness, business validation, and SLIs.
- **Stopping at SLI recovery:** ignoring remaining backlogs and reconciliation.
- **Lumping all errors into downtime:** obscuring partial degradation and functional scope.
- **Omitting estimated flags:** creating an illusion of false precision.
- **Treating correlation as causal proof:** two correlated events are not necessarily causally linked.
- **Recording only operator actions:** omitting the actual measured outcome of those actions.
- **Omitting provenance:** reviewers cannot verify the timeline.
- **Ignoring telemetry gaps:** conclusions may overlook critical windows.
- **Measuring RTO from failover time:** the service may not yet be serving traffic.
- **Inferring RPO from backup timestamps:** does not prove confirmed transactions survived.

## 21. Report Checklist

| Group | Verification Questions |
|---|---|
| Scope | Are service, dependencies, region, workload, and business flow clear? |
| Baseline | Were version, topology, SLIs, resources, queues, and data markers recorded? |
| Start | Are fault start and impact start distinguished? |
| Detection | Do alerts, observations, and acknowledgements have separate milestones? |
| Mitigation | Are action start, completion, and measured effectiveness separated? |
| Recovery | Do technical, readiness, business, SLI, and data recovery have distinct milestones? |
| Time quality | Are UTC, timezone, clock skew, precision, and event/observation times clear? |
| Correlation | Can trace, request, transaction, workflow, and experiment IDs be linked? |
| Confidence | Which milestones are confirmed, estimated, inferred, or unknown? |
| SLI/SLO | Are the impact window and return to SLO measured using the right denominator? |
| RTO/RPO | Are serving milestones and confirmed transactions reconciled? |
| Data | Are backlogs, replicas, events, duplicates, and reconciliation complete? |
| Evidence | Does every key milestone have a source and traceability? |
| Stability | Did SLIs remain stable across the confirmation window? |

## 22. Timeline and Conclusion Template

**Scope:** [service, dependencies, region, workload, business flow, and experiment ID].

**Baseline:** [version, topology, SLIs/SLOs, resources, queues, replica lag, and data markers].

**Fault:** [fault type, scope, activation time, and removal time].

**Impact window:** [impact start/end, affected functions, tenants/regions, and sample size].

**Detection/response:** [alert, acknowledge, triage, mitigation start/effective].

**Recovery milestones:** [technical recovery, readiness, smoke test, SLI recovery, data reconciliation, and stable recovery].

**Time quality:** [UTC, timezone, clock skew, precision, event/observation time, and confidence].

**Data correctness:** [confirmed transactions, missing/unknown transactions, queues, events, replicas, and invariants].

**RTO/RPO:** [milestone definitions, targets, actuals, and evidence].

**Gaps and assumptions:** [missing telemetry, estimated milestones, limitations, and assumptions].

**Conclusion:** [pass/fail, evidenced root cause, impact, actions, and owner].

## 23. Takeaways

The timeline must tell the complete story from pre-incident baseline until both service and data stabilize after recovery. Distinguish fault start, impact start, detection, acknowledgement, mitigation, technical recovery, service recovery, data reconciliation, and stable recovery. Every key milestone must cite its source and confidence level.

Synchronizing clocks, normalizing to UTC, separating event time from observation time, and using appropriate sequences/correlations prevent misordered timelines. The timeline should link SLI/SLO metrics with operator decisions, failovers, confirmed transactions, backlogs, and data reconciliation. RTO must be measured up to the defined service criterion; RPO must be proven against post-recovery data. When gaps exist, state them explicitly rather than fabricating precise timestamps. A traceable timeline enables reviewers to understand what happened, how far the system recovered, and which steps need improvement.
