# Reconstructing a Timeline from Multiple Evidence Sources

After a severe incident, teams often have scattered pieces of information: a dashboard shows errors rising at 10:02, application logs record an exception at 10:01:58, a trace times out at 10:02:04, deployment audit shows a release finished at 09:58, alert manager fired at 10:04, and a responder recalls receiving a call around 10:05. These timestamps may all be accurate, yet they were recorded by different systems, using different clocks, describing different events.

If a team simply sorts rows by displayed time, they might wrongly blame the deployment for the error, miss an earlier configuration change, or misjudge when customers first experienced impact. Using only the incident ticket may omit key technical events because tickets are often updated manually after the fact. Relying only on logs may miss user perspectives or decisions made on the bridge.

**Timeline reconstruction is the process of collecting, normalizing, correlating, cross-checking, and interpreting evidence to describe what happened, when, where, who/what recorded it, and with what confidence.** A good timeline preserves data provenance, separates facts from hypotheses, expresses uncertainty intervals, and lets others trace back to original evidence.

This lesson belongs to the **Post-Incident Analysis** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management capabilities from detection, impact classification, Incident Command organization, investigation, mitigation, and recovery verification, alongside emergency communication, blameless postmortems, runbook improvements, and response drills. This lesson focuses on **reconstructing a timeline from multiple evidence sources** so post-incident analysis is verifiable, fair, and useful for system improvement.

> **Principle:** Preserve original evidence; document source, time, collection method, and every transformation. Normalize for comparison without deleting original timestamps. One event occurring before another does not by itself prove causation.

## Learning Outcomes

After completing this lesson, learners can:

1. Define investigative questions and the scope of the timeline to reconstruct.
2. Gather evidence from monitoring, logs, traces, deployments, audits, paging, incident records, tickets, support, and witnesses.
3. Distinguish event time, observed time, ingestion time, processing time, recorded time, and report time.
4. Normalize time zones, clock skew, precision, and timestamp uncertainty while preserving original data.
5. Correlate events using incident IDs, request/trace IDs, deployment IDs, transaction IDs, and correlation keys.
6. Evaluate provenance, reliability, integrity, completeness, and limitations of each source.
7. Handle conflicting timestamps, late-arriving events, duplicates, missing data, and out-of-order records.
8. Build timelines with confidence ratings, evidence references, and separation of facts, inferences, and hypotheses.
9. Distinguish chronology from causality, triggers, contributing factors, and detection gaps.
10. Write auditable incident narratives, decision logs, and postmortem timelines.
11. Protect sensitive data and chain of custody when evidence has forensic requirements.
12. Practice timeline reconstruction through case studies, templates, and Game Days.

## 1. What Questions Does a Timeline Answer?

A timeline is not a dump of every log line. It is a curated event model answering the critical questions of an incident review.

### Investigative Questions

- When did impact begin, and within what bounds can it be determined?
- Which system emitted the first signal?
- When was the alert generated, delivered, received, and acknowledged?
- Which changes occurred before, during, or after impact began?
- Which services did the request/user journey traverse?
- Which dependency began slowing down or failing?
- Who made which decision, based on what evidence?
- When was mitigation executed, and when was its effectiveness verified?
- When did service recovery and business recovery occur?
- Did impact recur or spread to other cohorts?
- What was known at each point in time, versus discovered later?

### Choosing Scope

A timeline may cover:
- an entire incident;
- a service or dependency;
- a user journey;
- a transaction or workflow;
- a change/deployment;
- a region/tenant/cohort;
- a response episode;
- a security/forensic investigation.

Set scope before collecting. Too broad, and the timeline floods with irrelevant data; too narrow, and key dependencies or decisions may be missed.

## 2. How Timeline, Evidence Log, and Narrative Differ

| Artifact | Purpose | Content |
|---|---|---|
| **Evidence inventory** | Lists collected evidence sources. | Files/queries/references, owner, retention, integrity, access. |
| **Evidence log** | Tracks each artifact and handling steps. | Collected at, collected by, source, checksum, location, transformations. |
| **Event timeline** | Orders relevant events chronologically. | Event time, description, source, confidence, correlation. |
| **Decision log** | Captures decisions and authority. | Decision, options, approver, rationale, conditions, outcome. |
| **Incident narrative** | Explains what unfolded clearly. | Context, sequence of events, impact, response, recovery. |
| **Causal analysis** | Evaluates why the event occurred. | Mechanisms, conditions, contributing factors, evidence, uncertainty. |

These artifacts link together but do not replace one another. The timeline records events; the narrative explains the progression; causal analysis argues mechanisms and contributing conditions.

## 3. Types of Evidence Sources

| Source | Evidence Typically Provided | Known Limitations |
|---|---|---|
| **Metrics/monitoring** | Error rate, latency, saturation, availability, SLO burn. | Sampling, aggregation windows, scrape delay, labels. |
| **Logs** | Exceptions, request outcomes, application state, audit messages. | Clock skew, sampling, retention, parsing, missing context. |
| **Distributed traces** | Request path, span timing, dependency latency, trace IDs. | Sampling, missing spans, clock alignment, partial traces. |
| **Deployment/change system** | Builds, rollouts, config/feature flags, approvals, rollbacks. | Planned time differs from execution time; control plane may lag. |
| **Infrastructure/orchestrator events** | Pod/node/VM lifecycle, scheduling, restarts, scaling. | Event retention, event aggregation, controller semantics. |
| **Database/ledger** | Commits, transaction states, locks, replication, audits. | Source of truth, time zones, transaction commit vs. request time. |
| **Queue/stream platform** | Publish, delivery, consume, ack, offset, lag. | Broker timestamp differs from occurrence; replays/duplicates. |
| **Alert/on-call platform** | Firing, routing, delivery, acknowledgement, escalation. | Provider accepted does not guarantee device received. |
| **Incident system** | Declarations, role assignments, decisions, mitigations, resolution. | Manual entries may lag actual events. |
| **Chat/bridge/meeting notes** | Handoffs, hypotheses, decisions, status, human context. | Message time does not prove an action finished. |
| **Support/customer reports** | User-visible symptoms, affected cohorts, reported onset. | Onset is often estimated; reports may duplicate. |
| **External provider status** | Outage notices, API status, support responses. | Provider timestamps/descriptions may be coarse or updated retroactively. |
| **Operator terminal/audit** | Commands, actors, targets, exit/results, change records. | Command execution does not prove desired outcome. |
| **Business records** | Orders, payments, inventory, entitlements, workflow outcomes. | Eventual consistency, corrections, reconciliation. |

No single source is right for every event. Pick sources matching the question's semantics: deployment audits for actual rollouts; ledgers for financial states; alert manager for alert firing; incident system for declarations; user transaction evidence for impact.

## 4. Defining an Event Taxonomy Before Assembling the Timeline

Use event types with stable names and semantics.

| Event type | Description | Example |
|---|---|---|
| impact_started | Users/services begin experiencing impact. | First failed transaction per SLI. |
| signal_observed | Monitoring observes a signal. | Error ratio exceeds threshold in sample. |
| alert_fired | Rule triggers an alert. | Alert lifecycle moves to firing. |
| notification_delivered | Notification sent successfully per receipt semantics. | Paging provider logs delivered. |
| acknowledged | Responder acknowledges alert. | On-call ack event. |
| incident_declared | Incident formally declared. | Incident record opened. |
| change_executed | Change executed. | Rollout/rollback/config update. |
| mitigation_applied | Impact-reduction measure deployed. | Traffic shifted across regions. |
| mitigation_verified | Impact reduced per criteria. | SLI/synthetics pass over window. |
| service_recovered | Service meets technical recovery criteria. | Error rate and latency reach target. |
| business_recovered | Business journey/state verified. | Payment/order reconciliation passes. |
| impact_recurred | Impact recurs. | Error spike returns in region B. |

The taxonomy should support domain-specific event types, without using different names for identical semantics across services lacking a mapping.

## 5. Distinguishing Timestamp Types

A single record can contain multiple timestamps. Never assume a field named `timestamp` always means the same thing.

| Timestamp | Meaning |
|---|---|
| **Occurred/event time** | When the event happened at the source. |
| **Observed time** | When an agent/monitor observed the event. |
| **Ingestion/received time** | When the pipeline received the data. |
| **Processing time** | When the pipeline processed/indexed it. |
| **Recorded time** | When a person/system logged the event in an incident/ticket. |
| **Delivery time** | When a notification reached an endpoint/channel per receipt. |
| **Acknowledgement time** | When a responder acknowledged. |
| **Report time** | When a dashboard/report aggregated or published it. |

### Example

An exception happens at 10:01:58 per app clock, the collector receives it at 10:02:07, indexing completes at 10:02:10, and the scribe writes it to the timeline at 10:09. Using recorded time as event time makes the exception look like it happened after the alert or mitigation.

### Rules

- Keep raw timestamps and original field names.
- Store normalized UTC timestamps separately.
- Keep ingestion/processing timestamps to measure pipeline delay.
- Record source clock and time zone/offset.
- Do not replace event time with record time when the source gives reliable event time.
- If a timestamp is a manual estimate, tag it as estimated.

## 6. Normalizing Time Zones and Time Formats

### Storage Conventions

- Use UTC for canonical timestamps whenever possible.
- Preserve the original offset/time zone if supplied by the source.
- Display in a consistent time zone for the incident record or audience.
- Use ISO 8601 format with offsets.
- Record actual precision (seconds, milliseconds, microseconds).
- Never mix un-offset local times with UTC.

### Example

~~~text
Raw source: 2026-12-01 10:02:11 +07:00
Normalized: 2026-12-01T03:02:11Z
Display ICT: 2026-12-01 10:02:11 ICT
~~~

These represent the exact same instant. The timeline must state the display time zone to avoid seven-hour shifts when merging international systems.

### Daylight Saving Time

If sources reside in DST regions, store timestamps with explicit offsets or UTC; never just local zone names. When converting, use a reliable time zone database and keep raw values for reproducibility.

## 7. Clock Skew, Drift, and Accuracy

Machines may not be perfectly synchronized. Node A is 35 seconds fast, the database is 12 seconds slow, and the collector is close to UTC. Sorting logs by raw timestamps could make a response appear before its request.

### Distinctions

- **Precision:** granularity of the timestamp value.
- **Accuracy:** how close the timestamp is to actual true time.
- **Resolution:** smallest time step the source can record.
- **Clock offset:** difference between the source clock and reference.
- **Clock drift:** change in offset over time.
- **Uncertainty:** possible margin of error.

A timestamp with six decimal places does not prove microsecond accuracy.

### How to Check

- NTP/chrony status and sync history;
- host/VM/container clock sources;
- provider timestamp semantics;
- database commit times;
- trace context and span timing;
- broker sequences/offsets;
- known clock correction events.

Do not apply an assumed offset across the entire incident without determining host- and window-specific offsets. Record uncertainty and cross-check with independent milestones.

## 8. Correlating Events with Correlation Identifiers

Close timestamps alone are not enough to claim two records belong to the same request or incident.

### Useful Identifiers

- incident ID;
- alert fingerprint/alert ID;
- trace ID/span ID;
- request ID/correlation ID;
- transaction/business intent ID;
- order/payment/provider reference;
- deployment/change ID;
- pod/container/host/node identity;
- queue topic/partition/offset/message ID;
- tenant/region/service/operation;
- actor/user/service identity in audits.

### Correlation Rules

- Prefer stable IDs propagated across workflows.
- Preserve each system's original ID.
- Document mappings between external and internal IDs.
- Do not use raw PII as correlation keys when tokenized/pseudonymous IDs work.
- If correlation relies solely on time/service/cohort, mark it as inferred linkage.
- Do not link two events merely because they share message text.

### Example

Request `req-83` carries trace `tr-21`, calling `checkout-api` → `payment-adapter` → `provider`. App logs and traces join by trace ID; the payment provider has its own reference `pay-992`; the business ledger has transaction ID `txn-54`. A mapping table bridges from request to payment outcome without exposing customer details.

## 9. Provenance: Knowing Where Evidence Came From

Provenance answers: who created the evidence, which system recorded it, when and how it was collected, what transforms occurred, and where it is stored now?

### Minimum Metadata

| Field | Meaning |
|---|---|
| evidence_id | Unique ID of the artifact/event. |
| source_system | System that originated the data. |
| source_record_id | Original ID within the source system. |
| collected_at | Collection timestamp. |
| collected_by | Person/service that collected it. |
| event_time_raw | Original timestamp. |
| event_time_utc | Normalized timestamp. |
| ingested_at | Pipeline receipt timestamp. |
| correlation_ids | Linking IDs. |
| integrity_ref | Checksum/hash or audit reference if appropriate. |
| location/access | Storage location and access permissions. |
| transformations | Parsing, redaction, time zone conversion, filtering. |
| quality/confidence | Verified, corroborated, estimated, disputed. |

Provenance tells reviewers whether the timeline is reproducible from original evidence or relies only on edited summaries.

## 10. Preserving Evidence and Chain of Custody

Not every incident needs strict forensic chain of custody. However, when security, data exposure, fraud, legal hold, or audit requirements apply, evidence collection and handling must follow dedicated procedures.

### Safe Practices

- Record who collected it, when, with what tool, and why.
- Keep originals in access-restricted locations.
- Create working copies for analysis; never modify originals.
- Generate checksums/hashes per policy and store results.
- Log every access, copy, transfer, or redaction.
- Synchronize clocks and document uncertainty.
- Protect credentials, PII, payment data, and secrets.
- Hand off to Security/Legal/Privacy Owners when evidence has forensic requirements.
- Do not reboot/kill processes or wipe volatile data before assessing evidence preservation needs, unless urgent containment is decided under policy.

### When Evidence Is Sensitive

Executive timelines may hold only references to restricted artifacts. Never copy raw memory dumps, customer records, tokens, or exploit details into widely distributed postmortems.

## 11. Evaluating Source Reliability

No source is always accurate. Reliability depends on event semantics, instrumentation, retention, clocks, integrity, and collection methods.

| Source | Strengths | Risks |
|---|---|---|
| Automated audit event | Has actor, action, timestamp, and ID. | Clock/source semantics may skew; retention. |
| Metrics backend | Consistent trends and aggregations. | Sampling/windows, labels, missing series. |
| Application logs | Context and error details. | Sampling, clocks, buffering, duplicates. |
| Trace | Links requests/dependencies. | Partial traces, sampling, cross-host clocks. |
| Database commit/audit | Committed state. | Transaction semantics, replication delay. |
| Incident timeline | Decisions/roles/status. | Manual entries may be late or incomplete. |
| Chat message | Context and real-time exchange. | Message does not prove action/decision completed. |
| Human recollection | Explains context absent from telemetry. | Memory limits, estimates, hindsight bias. |
| Customer report | User-visible impact. | Report time differs from onset; cohort selection bias. |

### Confidence Labels

- **Verified:** event recorded by a source with clear, auditable semantics.
- **Corroborated:** multiple independent sources support the same event/window.
- **Estimated:** calculated with an estimation method lacking an exact timestamp.
- **Inferred:** deduced from a chain of events; logic must be stated.
- **Disputed:** conflicting sources remain unresolved.
- **Unknown:** insufficient evidence.

Do not invent a percentage confidence score without a defined evaluation model. Labels plus rationale are generally more transparent.

## 12. Collecting Evidence in Priority Order

Some evidence has short retention or is lost when processes/containers are replaced.

### Collection Priority

1. Incident timeline, alert history, and decision/communication logs.
2. Monitoring snapshots, SLI windows, metrics, and dashboard query references.
3. Available logs, including previous container logs if present.
4. Traces and request/business correlation IDs.
5. Deployment, config, feature flag, and change audits.
6. Orchestrator/node events and infrastructure audits.
7. Queue offsets, message IDs, retry/DLQ, and consumer state.
8. Database/ledger/audit records per permissions.
9. Customer/support reports and provider status history.
10. Volatile process/host evidence when specific questions exist and permission is granted.
11. Operator commands, approvals, terminal/audit records.
12. Reconciliation and recovery verification evidence.

Ordering can shift by incident. If security compromise is suspected, the Security Incident Lead determines evidence priority and containment. If data corruption is suspected, the Data/DB Owner prioritizes snapshots, audits, and transaction states.

### Recording Gaps

If logs expired past retention, traces weren't sampled, or events were lost, record:
- missing source;
- missing time range;
- reason if known;
- impact on conclusions;
- how to improve observability/retention.

Never fabricate timestamps to fill gaps.

## 13. Building a Timeline from Raw Events

### Practical Workflow

1. Select incident ID and scope.
2. Write the questions needing answers.
3. List relevant event types.
4. Identify authoritative/corroborating sources for each type.
5. Collect raw records and provenance metadata.
6. Normalize time zones while retaining raw timestamps.
7. Check clock skew/uncertainty.
8. Join records using correlation IDs.
9. Deduplicate events by ID/semantics, maintaining audits.
10. Sort by normalized event time, not ingestion time.
11. Attach confidence/quality flags.
12. Mark gaps, contradictions, and intervals.
13. Produce a readable timeline linked to evidence.
14. Review independently with source owners and incident participants.
15. Separate narrative/causal hypotheses from timeline facts.

### Mermaid: Evidence-to-Timeline Workflow

~~~mermaid
flowchart TD
    A["Define incident questions and scope"] --> B["Collect raw evidence"]
    B --> C["Record provenance and integrity"]
    C --> D["Normalize timestamps and clocks"]
    D --> E["Correlate IDs and deduplicate"]
    E --> F["Build event timeline"]
    F --> G["Mark confidence, gaps and conflicts"]
    G --> H["Cross-check with source owners"]
    H --> I["Publish timeline with evidence links"]
    I --> J["Separate chronology from causal analysis"]
~~~

## 14. Handling Conflicting Timestamps

Example:
- deployment audit says rollout finished 09:58;
- orchestrator event records new Pod Ready 10:00;
- application log records new version at 09:59:40;
- release tool records deploy finished 09:57 due to a clock 2 minutes fast.

Do not pick the timestamp that "looks plausible" without explanation.

### Resolution Workflow

1. Confirm what event each timestamp describes: command started, controller accepted, rollout complete, or process loaded version.
2. Inspect raw time zones/offsets and clock sources.
3. Determine planned time vs. actual event time.
4. Compare audit IDs, rollout revisions, pod UIDs, image digests, and application versions.
5. Find independent corroborating events.
6. Compute intervals if exact offsets cannot be determined.
7. Mark as disputed/estimated until evidence resolves it.
8. Record which timestamp was chosen for metrics and why.

### Sample Conflict Table

| Event | Source A | Source B | How to Handle |
|---|---|---|---|
| Rollout started | CI 09:55 | Cluster audit 09:57 | Distinguish pipeline start from cluster apply. |
| New Pod Ready | Controller 10:00 | App log 09:59:40 | Check clock offset and container startup. |
| Alert delivered | Paging API accepted 10:04 | SMS receipt 10:05 | Treat accepted and delivered as two events. |
| Mitigation effective | Command 10:15 | SLI stable 10:19 | Applied vs. verified. |

## 15. Late-Arriving, Duplicate, and Out-of-Order Events

### Late-Arriving Events

Events may reach the pipeline late due to buffering, retries, or network partitions. Store all of:
- `occurred_at`;
- `observed_at`;
- `ingested_at`;
- `processed_at`.

Order chronology by normalized event semantics/time; use ingestion delay as separate diagnostic information.

### Duplicate Events

An alert webhook might fire multiple times. Deduplicate using stable event IDs or fingerprints with clear semantics. Keep attempt counts to analyze reliability.

### Out-of-Order Events

`mitigation_verified` may be ingested before `mitigation_applied` due to pipeline lag. Never invert causation based on record arrival order. Use event times and causal references; if unclear, mark uncertainty.

### Corrections

When correcting a timestamp or event description:
- keep the old value;
- record the new value;
- record the reason/source;
- record the actor/approver;
- record `changed_at`;
- version the timeline/report.

Never silently alter history.

## 16. Reconstructing from Metrics and SLI Windows

Metrics are typically aggregated by scrape intervals or time windows. A dashboard timestamp might be a bucket boundary, sample time, or query evaluation time.

### What to Check

- scrape/poll interval;
- evaluation interval;
- range window;
- aggregation function;
- step/resolution;
- dashboard time zone;
- downsampling/retention tier;
- counter reset behavior;
- missing sample/no-data semantics;
- labels and cohort filters.

### Example

A dashboard shows error ratio rising in the 10:05–10:10 bucket. That does not prove impact started right at 10:05. The first failing request might have happened at 10:02 and aggregation only surfaced in the next bucket. For sharper onset bounds, use raw transactions/logs or probe boundaries.

## 17. Reconstructing from Logs and Traces

### Logs

Check:
- raw event timestamps;
- logger/host/container identity;
- request/trace/correlation IDs;
- severity and event types;
- sampling/drop policies;
- multiline parsing;
- buffering/shipping delays;
- previous container logs;
- retention.

A logged exception does not prove user-visible failure; the request might have retried successfully or caught the exception.

### Traces

Check:
- trace ID / span ID / parent span;
- service name/version;
- span start/end;
- status/errors;
- sampling decisions;
- missing child spans;
- cross-host clock assumptions;
- async messaging links.

An incomplete trace does not prove a dependency didn't run. Spans may be sampled/dropped or async context might not propagate.

### Joining Logs and Traces

Use trace IDs and request IDs. Without them, joining by service/operation/time window is inference only; record confidence and avoid claiming a log belongs to a specific request.

## 18. Reconstructing from Deployment and Configuration Changes

A change close to an incident warrants review, but temporal proximity alone does not prove causality.

### Collect

- commit/build/artifact digests;
- pipeline start/completion;
- approvals;
- change request IDs;
- deployment targets/environments/regions;
- rollout revisions;
- Pod/VM/container versions;
- config/secret/feature flag versions;
- rollback start/completion;
- operator/audit actors;
- canary metrics and verification.

### Distinguish Milestones

- CI job started;
- artifact built;
- approval granted;
- deployment requested;
- controller accepted;
- workload updated;
- new process started;
- traffic shifted;
- change verified.

A deployment can be "complete" in CI before traffic shifts. Timelines should reflect events corresponding to actual runtime changes.

## 19. Reconstructing from Database, Queue, and Business Evidence

### Database

Distinguish:
- request received;
- transaction started;
- commit/rollback;
- replication applied;
- read model updated;
- audit record written.

Database query time is not necessarily transaction commit time. Use transaction/audit IDs and sources of truth.

### Queue/Stream

Distinguish:
- event produced;
- broker accepted;
- delivered to consumer;
- processing started;
- side effect committed;
- message acked;
- retry/DLQ;
- offset/checkpoint advanced.

Consumer ack does not prove business side effects completed if application semantics differ.

### Business Systems

Orders, payments, inventory, identity, and ledgers may be eventually consistent. Use business IDs and state transition histories to reconstruct outcomes; do not rely solely on API response timestamps.

## 20. Reconstructing from Chat, Bridge, and Witness Accounts

Human communication captures vital context:
- who detected;
- who took ownership;
- which hypotheses were raised;
- which decisions were approved;
- why an option was ruled out;
- handoffs and escalations;
- information absent from telemetry.

### Limitations

- message send time differs from action execution time;
- message edits/deletes can alter content;
- participants may misremember order;
- "deployed" could mean started, finished, or merely requested;
- hypothetical statements may later be quoted as conclusions.

### How to Record

- keep timestamps and links/references to messages/meeting notes;
- note speaker/role;
- distinguish direct quotes, paraphrases, and recollections;
- follow up to clarify event semantics;
- attach confidence;
- exclude privileged/sensitive content from broad audiences.

Recollections are valuable evidence, but should be corroborated when possible.

## 21. Chronology Is Not Causality

This is a common pitfall in post-incident analysis.

If a deploy happened before an incident, that only establishes order. To argue the deploy contributed to the incident, you need a plausible mechanism and linking evidence.

### Distinctions

- **Temporal precedence:** A occurred before B.
- **Correlation:** A and B changed together or appeared related.
- **Trigger:** event activating a failure mode under specific conditions.
- **Contributing factor:** condition increasing likelihood or impact.
- **Root cause/causal mechanism:** mechanism explaining how failure happened; an incident may have multiple conditions.
- **Coincidence:** nearby events with no proven connection.

### Hypothesis-Testing Questions

1. Is there a technical/business mechanism connecting A to B?
2. What evidence confirms that mechanism?
3. Did services/regions/cohorts without the change also fail?
4. Were other changes occurring at the same time?
5. On rollback/mitigation, did symptoms respond as predicted?
6. Does an alternative hypothesis fit the evidence better?
7. Do timeline gaps hide intervening events?
8. What would disprove the current hypothesis?

Never substitute "happened after deploy" for causal analysis.

## 22. From Timeline to Causal Graph

A timeline shows sequence; a causal graph shows hypothesized or evidence-backed relationships.

~~~mermaid
flowchart TD
    A["Connection pool limit changed"] --> B["Pool saturation"]
    C["Traffic burst"] --> B
    B --> D["Request queue grows"]
    D --> E["Checkout latency rises"]
    E --> F["Timeouts and user impact"]
    G["Alert pending window"] --> H["Detection later"]
    F --> H
~~~

The diagram illustrates how multiple conditions can contribute together. Every arrow needs evidence or must be tagged as a hypothesis. Never treat a causal graph as truth simply because it looks neat.

### Evidence Mapping

| Hypothesis/Edge | Supporting Evidence | Refuting/Missing Evidence | Confidence |
|---|---|---|---|
| Pool saturation → queue growth | Pool utilization and wait time rose before latency. | One region lacked pool metrics. | Corroborated, coverage gap. |
| Queue growth → timeout | Trace spans and request timeouts rose together. | Some traces sampled out. | Supported. |
| Deploy → pool limit changed | Config audit and revision ID. | Need to verify loaded config on all replicas. | Inferred/partial. |

## 23. Handling Gaps and Uncertainty Levels

Not every event has a precise timestamp.

### Forms of Uncertainty

- interval: occurred between last-known-good and first-known-bad;
- approximate: estimated by user/responder;
- clock uncertainty: source clock skewed within a range;
- missing: event absent;
- disputed: two sources conflict;
- partial: only part of a workflow/trace exists;
- inferred: deduced from other event sequences.

### What the Timeline Should Show

- `10:00:00–10:01:00`: impact onset interval;
- `~10:05`: responder recollection, approximate;
- `10:02:11Z ± 20s`: clock uncertainty;
- `unknown`: event undetermined;
- `disputed`: sources disagree.

Do not collapse an interval into a point timestamp just to make math easier without documenting the method.

## 24. Evidence Matrix and Confidence

### Sample Evidence Matrix

| Claim/Event | Source | Raw Reference | Time Quality | Corroboration | Confidence |
|---|---|---|---|---|---|
| Impact began | Business transaction | Query ref Q1 | Interval 10:00–10:02 | Synthetic probe | Corroborated |
| Deploy completed | Cluster audit | Event ID E2 | UTC, verified | CI revision | Verified |
| Alert fired | Alert manager | Alert ID A3 | UTC, verified | On-call platform | Verified |
| Responder engaged | Incident bridge | Meeting ref M4 | Approximate | Incident timeline | Estimated |
| Business recovered | Ledger/reconciliation | Report R5 | UTC, verified | Business Owner | Verified |

### Claims Must Trace to Evidence

A postmortem sentence like "the database connection pool exhausted at 10:02" needs links to:
- metric/query or log;
- service/instance scope;
- event time/ingestion time;
- threshold/definition;
- source owner;
- confidence.

If it is only a hypothesis, write "current evidence suggests..." or "one hypothesis under check is...".

## 25. Standard Timeline for Incident Reviews

### Table Template

| Time UTC | Time ICT | Event | Service/Scope | Source/Reference | Confidence | Notes |
|---|---|---|---|---|---|---|
| 03:00:12 | 10:00:12 | First failed transaction | checkout/region A | Business event B1 | Verified | Impact evidence. |
| 03:01:00 | 10:01:00 | Error ratio observed | checkout | Metrics M1 | Verified | Bucket/window noted. |
| 03:04:00 | 10:04:00 | Alert fired | checkout | Alert A1 | Verified | Rule v3. |
| 03:05:00 | 10:05:00 | Responder acknowledged | on-call | Ack P1 | Verified | Human ack. |
| 03:08:00 | 10:08:00 | Incident declared | incident | INC-801 | Verified | IC assigned. |
| 03:18:00 | 10:18:00 | Traffic shifted | region A → B | Change C1 | Verified | Mitigation applied. |
| 03:22:00 | 10:22:00 | SLI verified | checkout | Query M2 | Corroborated | Mitigation effective. |
| 03:30:00 | 10:30:00 | Business recovery verified | checkout | Recon R1 | Verified | Pending transactions checked. |

Timestamps in this example are hypothetical. Keep UTC and ICT columns separate; never mix two time zones in one timestamp column.

### Timeline Event Record in YAML

~~~yaml
event_id: "EV-801-001"
incident_id: "INC-801"
event_type: "impact_started"
description: "First verified failed checkout transaction"
service: "checkout-api"
scope:
  region: "region-a"
  operation: "create-order"
time:
  raw: "2026-12-01T10:00:12+07:00"
  occurred_at_utc: "2026-12-01T03:00:12Z"
  observed_at_utc: "2026-12-01T03:00:14Z"
  ingested_at_utc: "2026-12-01T03:00:18Z"
time_quality: "verified"
source:
  system: "business-events"
  record_id: "B1"
  owner: "Checkout Data Owner"
correlation:
  request_id: "req-83"
  trace_id: "tr-21"
  transaction_id: "txn-54"
evidence_ref: "restricted://evidence/EV-801-001"
transformations:
  - "Timezone normalized to UTC; raw value retained"
confidence: "corroborated"
notes: "No customer PII copied into the timeline"
~~~

## 26. Example: Reconstructing an Incident from Multiple Sources

Suppose checkout errors rose after a change. Collected sources:

| Source | Record | Timestamp | Initial Meaning |
|---|---|---|---|
| Change audit | CH-44 | 09:56 | Config update applied. |
| Cluster event | EV-1 | 09:58 | Pod template revision changed. |
| App log | LG-9 | 10:00:17 | Connection pool warning. |
| Business event | TX-7 | 10:00:24 | First failed order attempt. |
| Metrics | MT-2 | 10:01 | Error ratio rose in bucket. |
| Alert manager | AL-5 | 10:04 | Alert firing. |
| Paging platform | PG-2 | 10:04:08 | Notification delivered. |
| Incident record | INC-801 | 10:08 | Incident declared. |
| Change audit | CH-45 | 10:18 | Rollback executed. |
| Metrics/synthetics | MT-8 | 10:22 | Technical recovery verified. |
| Ledger reconciliation | RC-1 | 10:31 | Business transactions reconciled. |

### Analysis Approach

1. Change audit and cluster events show the config update was applied before impact.
2. App warnings preceded business failures, but we must confirm they share the same pool/replica/region.
3. Business events are direct evidence of user impact; metric buckets only show aggregate trends.
4. Alert firing occurred after impact; notification delivery and acknowledgement are distinct milestones.
5. Rollback executed at 10:18 is mitigation applied; metrics/synthetics verified at 10:22.
6. Business reconciliation at 10:31 confirmed transaction states; service recovery and business recovery differ.
7. To conclude the config change caused pool saturation, we must verify the config actually loaded, pool limits changed, and the mechanism leading to warnings/timeouts.

### Resulting Timeline Summary

- 09:56 — Config update applied (verified).
- 09:58 — New workload revision observed (verified).
- 10:00:17 — Pool warning logged (verified; scope to confirm).
- 10:00:24 — First failed order evidence (verified).
- 10:01 — Aggregate error ratio increased (verified; 1-minute bucket resolution).
- 10:04 — Alert fired (verified).
- 10:04:08 — Notification delivered (verified).
- 10:08 — Incident declared (verified).
- 10:18 — Rollback executed (verified).
- 10:22 — Technical recovery verified (corroborated).
- 10:31 — Business reconciliation verified (verified).

### What Cannot Yet Be Concluded

The timeline supports the hypothesis that the config change is related, but alone cannot prove the causal mechanism. Config diffs, runtime-loaded values, pool utilization, request traces, and region/replica comparisons are still needed.

## 27. Separating Facts, Inferences, Hypotheses, and Decisions

| Type | How to Record | Example |
|---|---|---|
| **Fact** | Directly backed by evidence. | Alert fired at 10:04 per event ID A5. |
| **Inference** | Conclusion deduced from multiple facts. | Pool saturation may have contributed to rising timeouts. |
| **Hypothesis** | Explanation under testing. | New config may have lowered connection limits. |
| **Decision** | Choice approved by someone with authority. | IC/approver approved rolling back revision R42. |
| **Unknown** | Insufficient evidence. | Exact impact onset could not be determined. |
| **Correction** | Audited edit to prior info. | Timestamp adjusted after verifying clock offset. |

Never make a hypothesis in the timeline look like a fact. If a hypothesis is disproved, retain history and mark it disproved; this helps reviewers understand the reasoning process.

## 28. Avoiding Hindsight Bias During Reconstruction

Once the root cause is known, every earlier sign looks obvious. But responders at the time did not have post-incident hindsight.

### Known-at-the-Time Reconstruction

For each decision:
- decision timestamp;
- person/role deciding;
- facts available then;
- hypotheses under consideration;
- unknowns;
- viable options;
- risks/guardrails;
- observed results after the decision.

### Example

Do not write: "The team ignored a clear pool saturation alert."

Write: "At 10:02, the dashboard showed a warning on one replica, but there was no actionable alert; the team was handling an error spike and had not established that the warning shared the same scope. After cross-checking traces and pool metrics, the warning was identified as an early sign of the same failure mode."

Evaluate decisions by the information available at the time, not post-incident findings.

## 29. Privacy, Access Control, and Redaction

Timelines may contain:
- customer IDs;
- emails/phone numbers;
- payment references;
- auth tokens/session IDs;
- hostnames/internal topology;
- vulnerability details;
- employee names;
- legal/security investigation context.

### Rules

- Keep only necessary identifiers; use pseudonymous/correlation IDs where appropriate.
- Never copy secrets/tokens into timelines.
- Link to restricted evidence rather than embedding raw content.
- Permission by audience and purpose.
- Redact working copies; keep originals per policy.
- Log who performed redaction and why.
- Follow retention, legal hold, and security policies.
- Never send raw evidence to public postmortems or wide channels.

## 30. Reviewing the Timeline with Source Owners and Participants

Before using a timeline as the basis for a postmortem:
- Service Owner confirms event semantics and service scope.
- Observability Owner confirms queries, windows, and sampling.
- Platform/DB/Queue Owners confirm audit/event timestamps.
- On-call Owner confirms delivery/ack semantics.
- Business/Data Owner confirms impact and transaction outcomes.
- IC/Scribe confirms decisions, roles, and incident lifecycle.
- Security/Legal review evidence if special requirements apply.

Reviewing is not about forcing everyone to agree on one story. Where disagreements persist, document the disputed claim, evidence on both sides, and steps needed to resolve it.

## 31. Writing an Incident Narrative from the Timeline

A good narrative describes:
1. service context and related changes;
2. impact onset and detection;
3. scope/cohorts;
4. investigation and hypotheses at each point;
5. mitigations and verification evidence;
6. service/business recovery;
7. unknowns and residual impact;
8. causal findings in a separate section.

### Short Narrative Template

"At 09:56 ICT, config revision R42 was applied to checkout-api. Business evidence shows the first create-order request failed at 10:00:24 ICT in region A. Aggregate error ratio rose in the 10:01 bucket; alerting fired at 10:04 and notification reached on-call at 10:04:08. The incident was declared at 10:08. The team spotted pool warnings on several replicas and inspected runtime config; rollback of R42 executed at 10:18. Technical SLIs and synthetic journeys stabilized in the verification window at 10:22; transaction reconciliation completed at 10:31. The link between R42 and pool saturation is being verified via config diffs and runtime evidence."

The narrative sticks to facts and avoids asserting causation before evidence supports it.

## 32. Timeline Reconstruction Anti-Patterns

| Mistake | Consequence | Right Practice |
|---|---|---|
| Using only the incident ticket. | Misses technical events and raw timestamps. | Combine multiple sources by semantics. |
| Sorting by ingestion time. | Late events distort chronology. | Use occurred/event time and keep ingest time separate. |
| Recording timestamps without time zones. | Hour shifts when merging sources. | UTC + raw offset + display zone. |
| Trusting microsecond timestamps as accurate. | Overstates clock accuracy. | Record precision and uncertainty. |
| Linking events solely by close time. | False correlation. | Use stable IDs; mark inferred links. |
| Labeling pre-incident deploy as root cause. | Confuses chronology with causality. | Verify causal mechanisms and alternative hypotheses. |
| Using chat messages as proof of command completion. | Confuses talk with execution. | Check audit, command, and change results. |
| Dropping missing data. | Timeline appears falsely certain. | Document gaps, coverage, and impact on conclusions. |
| Editing raw evidence directly. | Loses provenance and auditability. | Keep originals; make working copies and correction logs. |
| Merging mitigation applied with verified. | Evaluates recovery prematurely. | Record action and verification separately. |
| Presenting hypotheses as facts. | Blameful or wrong-cause postmortems. | Fact/inference/hypothesis labels. |
| Judging responders with hindsight. | Ignores information available at decision time. | Reconstruct known-at-the-time context. |

## 33. Practice Exercises

### Exercise A — Clock Skew

App logs show an error at 10:02:30; database audit shows commit at 10:02:05; trace span ends at 10:02:12. The app host is 30 seconds fast, the DB clock is 5 seconds slow. How do you normalize?

*Guidance:* Verify offsets and when offsets were measured; save raw + normalized, record uncertainty; do not simply sort raw timestamps. Check transaction/request IDs and commit/span semantics.

### Exercise B — Deployment or Impact Onset?

CI reports deploy complete 09:55, cluster revision update 09:58, first failed transaction 10:01. Root cause is unknown. What goes in the timeline?

*Guidance:* Record three separate events with sources. Deployment precedes impact, but does not yet prove causality. Collect config diffs, runtime-loaded values, and dependency evidence.

### Exercise C — Alert Accepted vs. Delivered

Paging API accepted notification at 10:05; SMS receipt 10:06; responder ack 10:08. Which milestone to use?

*Guidance:* Keep provider accepted, delivered, and acknowledged as distinct events; choose delivery semantics per metric contract.

### Exercise D — Missing Trace

A request timed out, but has no trace. Logs show the request ID, and DB audit shows a transaction commit. Can you conclude the request never hit the DB?

*Guidance:* No. Trace sampling/instrumentation may be missing. Use request ID, DB transactions/audits, and logs; record confidence.

### Exercise E — Customer Report

A customer says errors began "about 15 minutes ago" at 14:30. Synthetics last passed at 14:18 and failed at 14:20. How to record impact onset?

*Guidance:* Record report received 14:30, reported onset approximate 14:15, synthetic interval (14:18, 14:20]. Do not pick a single point without evidence.

### Exercise F — 30-Minute Game Day

Assign IC, Scribe, App Owner, Observability, Platform, DBA, On-call, and Business Owner. The facilitator injects:

1. **Minute 0:** Checkout latency rises; dashboard shows bucket 10:00–10:05.
2. **Minute 4:** App logs exception 10:01:50, but collector ingested at 10:03:20.
3. **Minute 8:** Deployment audit records change 09:58; CI records complete 09:56.
4. **Minute 12:** Alert fired 10:04; notification provider accepted 10:04:02, but SMS delivered 10:05.
5. **Minute 16:** Scribe logs incident declared 10:07 per verbal recollection; incident system logs 10:09.
6. **Minute 20:** Rollback command ran 10:15; service SLI stabilized 10:19.
7. **Minute 24:** Business reconciliation confirmed at 10:28; one tenant still unknown.
8. **Minute 27:** Team must build a timeline with raw/normalized times, confidence, evidence references, and gaps.
9. **Minute 30:** IC requests a narrative separating facts, inferences, hypotheses, and decisions.

Evaluation: did the team preserve raw evidence, check clocks/semantics, join IDs, handle contradictions, and avoid premature causal claims?

## 34. Pre-Publication Timeline Checklist

### Scope and Sources

- [ ] Incident, service, region, cohort, and time window are clear.
- [ ] Investigative questions and event taxonomy are defined.
- [ ] Authoritative/corroborating sources for each event are recorded.
- [ ] Evidence inventory has source owners and references.
- [ ] Retention gaps and missing sources are recorded.

### Timestamps and Correlation

- [ ] Raw timestamps are preserved.
- [ ] UTC normalization and display time zones are clear.
- [ ] Event/observed/ingestion/processing/recorded times are separated.
- [ ] Clock skew, precision, and uncertainty are assessed.
- [ ] Stable IDs are used to link events.
- [ ] Duplicate/late/out-of-order events are handled with audits.

### Interpretation and Governance

- [ ] Fact/inference/hypothesis/decision/unknown are separated.
- [ ] Confidence and rationale are recorded.
- [ ] Chronology is not interpreted as causality without evidence.
- [ ] Contradictions are resolved or kept in disputed status.
- [ ] Privacy/access/retention are checked.
- [ ] Source owners/IC/Business Owner reviewed where appropriate.
- [ ] Every correction has old/new values, reason, and actor.
- [ ] Timeline links back to original evidence and is versioned.

## 35. Postmortem and Improving Evidence Readiness

A good timeline does more than retell the incident. It reveals what observability, audits, and incident processes are lacking.

### Post-Check Questions

1. Which important events lacked reliable timestamps?
2. Which sources lacked retention or suffered sampling/drops?
3. Were there clock skew or time zone mismatches?
4. Were correlation IDs propagated across services, queues, and providers?
5. Did the incident timeline have late manual entries?
6. Did deployment audits reflect runtime-loaded versions?
7. Were mitigation applied/verified and service/business recovery distinguished?
8. Was volatile evidence lost after restarts or Pod replacements?
9. Were there duplicate, late, or out-of-order events?
10. Which claims remain disputed or inferred?
11. Were privacy/forensic controls appropriate?
12. Can reviewers reproduce conclusions from evidence?
13. Which arrows in the causal graph lack support?
14. Which corrective actions are verifiable?

### Sample Actions

| Finding | Improvement | Verification |
|---|---|---|
| Unable to trace requests across services. | Propagate trace/correlation IDs. | Distributed trace drill. |
| Event time and ingestion time mixed. | Standardize event schema with separate timestamp fields. | Inject collector backlog. |
| Clock skew scrambled ordering. | NTP/chrony monitoring and clock quality metadata. | Simulate clock offset. |
| Deployment audit unclear on runtime state. | Emit loaded revision/image/config in telemetry. | Rollout/rollback exercise. |
| Pod replacement lost logs. | Centralized log shipping and previous-log capture runbook. | Delete/replace Pod drill. |
| Timeline relied on chat recollections. | Structured decision/action events and Scribe template. | Tabletop timeline reconstruction. |
| Sensitive evidence copied broadly. | Restricted evidence store and redacted working copies. | Security/privacy review. |
| Hypothesis became root cause too early. | Evidence-to-claim mapping and independent review. | Sample postmortem review. |
| Missing data went unrecorded. | Evidence inventory and gap register. | Incident with telemetry outage. |

Each action needs an owner, deadline, completion criteria, and a retest. Never blame the timeline scribe; improve event schemas, clocks, retention, correlation, audits, and review processes.

## Key Takeaways

**Timeline reconstruction is assembling evidence with provenance, not sorting logs by timestamp to tell a story.** Define scope and an event taxonomy; collect raw evidence from monitoring, logs, traces, change/audit systems, paging, incident records, business systems, and witnesses. Keep raw timestamps, normalize to UTC carefully, distinguish event/observed/ingestion/processing/recorded times, and evaluate clock skew, precision, and uncertainty. Link events with stable correlation IDs; handle late, duplicate, out-of-order, missing, and disputed records transparently. Attach confidence and evidence links to every claim; separate facts, inferences, hypotheses, decisions, and unknowns. **Chronology does not automatically prove causality:** mechanisms and evidence are required, along with checking alternative hypotheses and what was known at decision time. Protect privacy and chain of custody where needed, and keep every correction audited so postmortems remain verifiable, fair, and grounded in concrete improvements.
