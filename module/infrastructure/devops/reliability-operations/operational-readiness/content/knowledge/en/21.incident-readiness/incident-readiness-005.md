# Verifying Evidence Collection and Impact Scoping

When a production alert fires, operations teams usually need to answer two questions before choosing a fix: what actually happened, and who or what is currently affected? A red dashboard alone is not enough to conclude the entire service is down; a few succeeding requests do not prove the incident is contained either. If a team relies on a single log line or an initial hunch, they risk missing impact, applying mitigation to the wrong scope, or closing the incident before data and workflows have recovered.

**Evidence collection and verification** is the process of gathering, preserving, cross-checking, and evaluating data from multiple sources to establish facts, chronology, plausible causes, and confidence levels. **Impact scoping** is identifying affected services, operations, regions, tenants, users, data, and time windows while distinguishing confirmed impact, at-risk scope, and areas lacking sufficient data to conclude.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, this capability underpins incident response and production handover. Because the module focuses on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident handling, on-call responders must know how to gather traceable evidence, map blast radius, update impact assessments as new data arrives, and prove recovery. An Operational Readiness Review (ORR) must confirm that data sources, access permissions, logging workflows, and investigative skills have all been tested.

## 1. Purpose of evidence collection

During an incident, evidence should help the team answer these questions in order:

1. Is this a real incident, or a telemetry glitch, false alarm, or expected change?
2. When did it start, is it ongoing, and how is it evolving?
3. Which user behaviors or service commitments are affected?
4. Which services, operations, regions, tenants, versions, or dependencies are involved?
5. Could any data or transactions be lost, duplicated, corrupted, or incomplete?
6. What changes occurred near the start time?
7. Which hypotheses are supported or refuted by evidence?
8. What mitigation reduces impact without destroying evidence or causing secondary failures?
9. What criteria prove the scope is controlled and the service has recovered?

A complete root cause is not required before starting impact mitigation. Teams can protect users based on confirmed symptoms while continuing root-cause investigation. However, clearly separate observed facts, hypotheses, and risk-based decisions.

### 1.1. Evidence vs. hypotheses

| Information type | Example | How to record |
|---|---|---|
| Observed event | `create_order` 5xx rate rose from 0.2% to 8% over 5 minutes | Metric source, query, filters, and time range |
| Specific record | Request with trace ID X ended in timeout at payment provider | Log/trace reference, timestamp, and scope |
| Change event | Release `2026.12.01-rc3` rolled out at 10:04 UTC | Deployment event or change record |
| Hypothesis | New release increases database connection hold time | Hypothesis statement, supporting evidence, and missing evidence |
| Provisional conclusion | Canary shows clear regression vs. stable post-rollout | Confidence level, scope, and review condition |
| Decision | Pause rollout to prevent impact expansion | Decision maker, timestamp, rationale, and expected result |

Never log a hypothesis as a confirmed root cause. When evidence evolves, update conclusions while preserving decision history so other teams understand why investigation paths shifted.

### 1.2. Evidence must serve action

Each piece of collected data should tie to a question or decision: confirming impact, narrowing scope, selecting mitigation, assessing data risk, or proving recovery. Dumping excessive logs without focus slows response and creates unnecessary privacy risks.

## 2. Principles for evidence collection during incidents

### 2.1. Preserve before mutating

Before restarting, redeploying, failing over, replaying, or deleting resources, consider what diagnostic data will vanish or change:

- Container restarts can wipe local logs or process state.
- Failovers alter primary/replica roles and metrics.
- Queue replays change offsets, delivery counts, and message ordering.
- Rollbacks can eliminate direct side-by-side version comparisons.
- Deleting pods or nodes destroys ephemeral filesystems, process state, and local diagnostics.

When safe and permitted, capture volatile data first: alert payloads, current resource states, event timelines, process/runtime diagnostics, queue offsets, and log references. Never delay urgent actions needed to protect users or data; simply document why mutation preceded full evidence capture.

### 2.2. Collect in priority order

A reference sequence:

1. Record alert/incident ID, reporter, timestamp, and symptoms.
2. Save snapshots of SLI, error rate, latency, traffic, and saturation dashboards.
3. Document affected services/operations/regions/versions.
4. Collect deployment, config, failover, scaling, and dependency change events.
5. Save representative sample logs/traces along with queries/filters used.
6. Check data correctness, pending/unknown transactions, queue backlogs, and DLQs.
7. Gather deeper diagnostics aligned with hypotheses if safe and authorized.
8. Log mitigations, before/after results, and remaining impact.

Sequence may vary by incident type. Security incidents must follow strict evidence preservation and restricted access procedures; never access or copy data beyond authorized bounds.

### 2.3. Preserve provenance and context

When saving any finding, attach:

- Source system and environment.
- Query, filters, labels, and time range.
- Displayed timestamp and timezone.
- Person or service identity running the query.
- Retrieval time and reference storage location.
- Sampling, retention, or data limits if present.
- Any redaction, aggregation, or transformation applied.

A screenshot without filters or timestamps is hard to verify. Prefer saving versioned queries and access-controlled links; use snapshots when freezing a point-in-time state.

### 2.4. Do not expand blast radius while investigating

Avoid running heavy queries on saturated databases, dumping entire payloads, cranking up global log verbosity indiscriminately, or replaying messages solely to reproduce failures. Any diagnostic step capable of adding load or side effects needs explicit scope, limits, an owner, and stop conditions.

## 3. Evidence sources

No single telemetry source answers every question. Combining multiple sources cross-checks conclusions.

### 3.1. Metrics and SLIs

Metrics reveal trends and magnitude across total traffic or specific segments.

Commonly needed signals:

- Availability/success rate by service and operation.
- Error rate by error class/status.
- Latency p50/p95/p99 and timeouts.
- Request/arrival/processing rates.
- Queue depth, oldest message age, consumer lag, and DLQ counts.
- CPU, memory, GC, threads, connection pools, disk, and network saturation.
- Database sessions, lock waits, replication lag, and storage health.
- SLO/error budget burn rate.
- Telemetry pipeline health and ingest lag.

When citing metrics, state the aggregation and denominator. A 50% error rate across 2 requests is not equivalent to 50% across 2 million requests. Percentiles over tiny samples can mislead. When traffic is low, use absolute counts, wider windows, or supplementary synthetic checks.

### 3.2. Logs

Structured logs inspect concrete events:

- Where requests were rejected or timed out.
- Error classes, status codes, and dependency responses.
- Which jobs/consumers received, processed, retried, or dead-lettered messages.
- Active config revisions or feature flags loaded.
- Authentication/authorization failures.
- Business validation and reconciliation outcomes.

Logs need timestamps, service/version, environment, operation, and correlation context. Never treat a single `ERROR` log as proof of full-service failure; place it in context of volume, rate, and scope.

### 3.3. Distributed traces

Traces show request paths across gateways, applications, databases, brokers, and external providers—pinpointing slow spans, retry loops, or lost context across boundaries.

Traces are usually sampled, so:

- Never treat trace counts as total request counts.
- Note sampling policies and retention rates when known.
- Use metrics to quantify overall impact; use traces to diagnose specific paths.
- Prioritize error/high-latency traces under controlled policies.
- Link producers/consumers or async workflows using trace context and correlation references.

### 3.4. Events and change records

An event timeline may include:

- Deployment starts/completions and versions by cohort.
- Config/secret/feature flag revisions.
- Scaling, restarts, node replacements, and failovers.
- Schema migrations, data backfills, and queue replays.
- Network, DNS, certificate, or identity changes.
- Maintenance windows, provider incidents, and quota changes.
- Alert state changes, acknowledgements, mitigations, and incident updates.

A change occurring near incident start is a clue, not automatic proof of cause. Correlate change scope against error scope and technical evidence.

### 3.5. Audit trails and business records

Audit logs show who modified permissions, configurations, or resources. Business records identify which transactions succeeded, remain pending, duplicated, or became inconsistent.

For critical transactions, use safe business references, provider references, idempotency keys, or reconciliation records to verify state. Never assume a transaction failed merely from an HTTP timeout; the provider may have committed before the response dropped.

### 3.6. Synthetic checks and user reports

Synthetic checks validate key flows from an outside perspective. Customer support or user reports can uncover impact missed by internal telemetry segmentation.

Check:

- Do synthetic probes share the region, network path, and identity class of target users?
- Are failures isolated to test accounts or mock data?
- Do user reports contain timestamps, operations, regions, and symptoms sufficient for correlation?
- Can multiple reports be grouped into a failure pattern?

Passing synthetics do not guarantee all tenants or regions are healthy; failing synthetics must likewise rule out probe-specific issues.

## 4. Assessing evidence quality

Conclusions are only as reliable as the underlying data for the question asked.

| Criterion | Check question | Risk if unmet |
|---|---|---|
| Provenance | Which system produced it, who queried it, using what query? | Cannot reproduce or verify |
| Completeness | Are any instances, regions, tenants, or intervals missing? | Underestimating scope |
| Freshness | How far behind real time is the data? | Decisions based on stale state |
| Accuracy | Do metrics/logs match expected semantics and units? | Miscounting errors or durations |
| Representativeness | Does the sample represent the target traffic/segment? | Overgeneralizing from small samples |
| Integrity | Was data altered or stripped of source lineage? | Unreliable evidence |
| Accessibility | Can authorized roles access it? | Handoffs stall |
| Privacy | Does it contain unnecessary sensitive data? | Elevated security and compliance risk |

### 4.1. Telemetry gaps do not mean zero impact

If a log pipeline stops ingesting or an exporter disconnects, dashboards may look blank. That state is `unknown`, not `healthy`. Check telemetry health, heartbeats, dropped counts, collector backlogs, and independent signals like synthetic checks.

Distinguish clearly:

- `HEALTHY`: sufficient reliable evidence shows behavior within guardrails.
- `IMPACTED`: confirmed evidence shows behavior or data is affected.
- `AT_RISK`: no confirmed impact yet, but dependencies or conditions risk spread.
- `UNKNOWN`: data missing, delayed, or insufficient to conclude.
- `NOT_APPLICABLE`: component lies outside the defined incident scope.

Never mark a region/tenant `HEALTHY` simply because no alerts fired if telemetry from that region is down.

### 4.2. Checking sample representativeness

When sampling logs/traces, ask:

- Is sampling head-based or tail-based?
- Does it prioritize errors or high latency?
- Does it drop traffic from specific tenants or regions?
- Did retention or ingest caps drop records during the incident?
- Is the sample skewed toward one instance or client version?

Do not extrapolate global rates from biased samples without stating caveats. Use aggregate metrics for sizing and sample traces for diagnostics.

### 4.3. Checking clocks and timestamps

Distributed systems suffer clock skew. When constructing timelines:

- Normalize instants to UTC for cross-system comparison.
- Retain original local timezones/offsets when business-meaningful.
- Distinguish event time, ingest time, processing time, and query time.
- Document clock skew or timestamp uncertainty.
- Never infer causality solely from timestamp order if clock drift exceeds event spacing.

## 5. Preserving and managing evidence

### 5.1. Evidence register

Each piece of evidence should have an entry so others know what it is and where to locate it.

| Field | Content |
|---|---|
| Evidence ID | Unique identifier within the incident |
| Incident ID | Related incident |
| Source | Metrics/logs/traces/events/audit/business record |
| Scope | Service, operation, region, tenant, version, or resource |
| Time range | Window and timezone |
| Query/reference | Query, link, or storage location |
| Collected by | Actor/service identity that retrieved it |
| Collected at | Retrieval timestamp |
| Transformations | Aggregation, redaction, export, or sampling |
| Integrity | Hash/checksum or version/reference if appropriate |
| Access classification | Authorized access groups |
| Limitation | Sampling, missing data, retention, or clock uncertainty |

### 5.2. Chain of custody and integrity

For incidents requiring security, legal, or sensitive-data investigation, follow organizational evidence handling procedures. This may require:

- Storing immutable originals or references per policy.
- Logging actors, timestamps, sources, and every transfer.
- Computing checksums/hashes on exported artifacts when required.
- Restricting read, download, and share permissions.
- Logging access audits and retention windows.
- Never modifying originals; produce separate redacted copies and document transforms.

Not every operational incident needs full forensic handling. The Incident Commander coordinates with security/legal whenever intrusion signs, sensitive data, or special evidence preservation rules apply.

### 5.3. Protecting sensitive data

Evidence can contain emails, IP addresses, access tokens, session cookies, payment references, business payloads, or personal data. Collect only needed fields; mask/tokenize sensitive values; never paste raw payloads into public chats or overly broad incident channels.

Exclude secrets from timelines, screenshots, YAML reports, and tickets. Use secure references to RBAC-protected systems. When sharing with vendors, send only approved data stripped of unnecessary fields.

### 5.4. Retention and cleanup

Retain evidence per organizational policy, data classification, and investigation needs. Never delete logs or snapshots while an incident remains open. Afterward, clean up temporary data per policy while preserving references needed for post-incident review.

## 6. Building the incident timeline

The timeline helps teams track progression, correlate changes, and avoid memory-based disputes.

### 6.1. Milestones to record

- `T0`: earliest observed event or symptom.
- Alert created/firing and notification delivered.
- On-call acknowledged and Incident Commander assigned.
- Impact scope confirmed or expanded.
- Relevant deployments/configs/feature flags/failovers.
- Hypotheses proposed, tested, and refuted/confirmed.
- Mitigation started/completed.
- SLIs and business workflows beginning recovery.
- Backlog/data reconciliation completed.
- Incident de-escalated/closed and handoffs.

### 6.2. Distinguishing event time from detection time

Incidents often begin before alerts fire. Record separately:

- Actual event time if determinable.
- Telemetry recording time.
- System ingest/indexing time.
- Operator observation time.
- On-call acknowledgement time.

This measures detection latency and alert delivery latency accurately. If `T0` is unknown, log an estimated window and the evidence supporting that estimate.

### 6.3. Decision log

For each major decision, record:

- Decision and scope.
- Authorizing role.
- Timestamp and incident severity.
- Evidence reviewed.
- Remaining assumptions/risks.
- Expected result and stop conditions.
- Outcome after execution.

The decision log shows incoming shifts why rollouts were paused, traffic shifted, or jobs halted—preventing teams from repeating previously rejected actions.

## 7. Defining impact scope

Impact scoping must describe both breadth (which components/users) and depth (severity, duration, data, and affected workflows).

### 7.1. Core segmentation dimensions

| Dimension | Question |
|---|---|
| Service | Which services are directly or indirectly affected? |
| Operation/API | Which endpoints or workflows are failing/slow? |
| Region/zone | One region, zone, or entire deployment? |
| Tenant/customer segment | Which tenants or user groups are impacted? |
| Version/cohort | Canary only, one release, or all versions? |
| Instance/node | Single replica, node pool, or multiple clusters? |
| Dependency | Which database, broker, provider, identity, or network is involved? |
| Time | Start/end bounds? Intermittent waves? |
| Data | Which records, events, transactions, or partitions are at risk? |
| Workflow | Which steps completed, remain pending, duplicated, or unknown? |

Use only dimensions backed by real, authorized data. For tenant/user identities, prefer groupings or tokenized references; avoid putting personal identifiers into dashboards or alerts unnecessarily.

### 7.2. Distinguishing direct impact from dependency risk

- **Directly impacted:** evidence confirms operations or data for that target are failing/corrupted/slow.
- **Potentially impacted:** depends on a failing component or sits within unverified scope.
- **At risk:** no errors observed yet, but conditions risk eventual impact (e.g., growing backlog).
- **Confirmed unaffected:** verified by reliable sources showing zero impact within the specified window.
- **Unknown:** insufficient telemetry, coverage, or evidence to conclude.

Never call a tenant "unaffected" merely for lacking support tickets when logs for that tenant are not collected.

### 7.3. Mapping blast radius via dependency graphs

Draw or reference a dependency graph to trace how failures propagate.

```mermaid
flowchart TD
    U[User checkout] --> E[Edge/API Gateway]
    E --> O[Order API]
    O --> D[(Order Database)]
    O --> P[Payment Provider]
    O --> Q[Message Broker]
    Q --> W[Notification Worker]
    W --> N[Notification Provider]
```

If the payment provider times out, checkout suffers directly while the notification worker may remain healthy. If the broker fails, order creation might succeed while post-order workflows stall. Cross-check dependency graphs against actual telemetry and architecture, because automated traces often miss scheduled jobs, backups, secret rotations, or infrequent flows.

### 7.4. Separating error scope from alert volume

One alert may group many replicas; one service may fire dozens of alerts for a single failure domain. Never count alert volume as affected service count. Deduplicate by incident/failure domain and verify impact via service/operation/tenant evidence.

## 8. Quantifying impact severity

Impact scoping should present numbers with clear denominators and caveats.

### 8.1. Counts and rates

Example statements:

- 1 of 3 regions shows confirmed errors.
- 2 of 8 critical operations have success rates below SLO.
- 6.4% of `create_order` requests failed over 15 minutes.
- 420 transactions sit in `UNKNOWN` state requiring reconciliation.
- 18,000 messages have oldest age exceeding deadline.

When citing rates, include denominator, window, filters, and source. If using a sample, explicitly label it as a sample rather than global population rate.

### 8.2. User/customer impact

Count affected users/tenants only with valid definitions and data. One user may send many requests; one request may belong to a multi-step workflow. Separate:

- Failed request count.
- Incomplete workflow count.
- Unknown-state transaction count.
- Unique affected users/tenants.
- Users at risk from backlog/dependency issues.

Never add quantities with different units into one combined total.

### 8.3. Duration and recurrence

Log continuous impact duration and intermittent gaps. Services can recover briefly and relapse. Use timelines to distinguish one prolonged incident from multiple discrete waves.

### 8.4. Business impact

When possible, express impact in business outcomes:

- Transactions incomplete or in unknown states.
- Reports/data delayed past deadlines.
- Notifications not sent before required cutoffs.
- Orders created with downstream workflows stalled.
- Users unable to complete critical actions.

Do not invent financial loss figures or affected customer counts without validated data and domain owner sign-off.

## 9. Correlating timelines with recent changes

Changes near `T0` are strong investigative leads, but scope must still be verified.

### 9.1. Collecting change timelines

Check:

- Releases/versions by region, instance, and cohort.
- Config/secret/feature flag revisions.
- Database migrations and index changes.
- Network/DNS/TLS/firewall/routing updates.
- Autoscaling, node replacements, and capacity changes.
- Dependency/provider incidents or quota shifts.
- Scheduled jobs, batches, backfills, or replays.

### 9.2. Comparing cohorts

When canary/stable cohorts exist, compare identical operations, regions, traffic classes, and windows. Never compare low-traffic off-peak canaries against peak stable loads. Verify equivalent workload mixes and inputs.

### 9.3. Correlation is not causation

A release preceding an outage may be coincidental. Strengthen hypotheses by checking:

- Error fingerprints or latency regressions appear in the new version.
- Stable cohorts lack similar degradation under equivalent conditions.
- Traces/logs point to new code paths or changed behavior.
- Safe, approved rollbacks/pauses improve signals as predicted.
- Alternative explanations like provider outages or traffic spikes are checked.

Rollback improvement supports a hypothesis, yet does not prove root cause alone if multiple changes occurred concurrently.

## 10. Investigating data and business correctness

Healthy availability and latency do not guarantee valid data. Incidents can drop, duplicate, reorder, or delay records while technical dashboards stay green.

### 10.1. Classifying transaction states

For critical workflows, distinguish:

- `SUCCEEDED`: confirmed commit/completion evidence.
- `FAILED`: confirmed non-commit evidence; safe to retry per policy.
- `PENDING`: actively processing within time limits.
- `UNKNOWN`: timeout or lost response leaves side effects undetermined.
- `DUPLICATE`: multiple side effects for one logical operation.
- `INCONSISTENT`: related systems hold mismatched states.

Never convert `UNKNOWN` to `FAILED` just to force a retry. Query provider references, idempotency keys, outbox/inbox tables, ledgers, or systems of truth first.

### 10.2. Reconciliation

Reconciliation compares independent sources:

- Application transaction records.
- Database ledgers/systems of truth.
- Message broker publish/consume states.
- External provider transaction statuses.
- Downstream projections or reports.

Define reconciliation keys, time windows, expected states, and mismatch handling. Record results and checked record counts—never write simply "reconciled."

### 10.3. Watermarks and late data

For async pipelines, inspect event time, processing time, watermarks, oldest message age, and allowed lateness. Reports can miss data even if jobs report success. Identify which periods remain non-final and whether backfills/corrections are required.

## 11. Evaluating hypotheses and confidence levels

Incidents often spawn competing hypotheses. Maintain a hypothesis table to avoid locking onto one cause too early.

| Hypothesis | Supporting evidence | Counter/missing evidence | Confidence | Next step |
|---|---|---|---|---|
| New release caused regression | Canary error rate spiked right after rollout | Haven't compared stable under identical workload | Medium | Compare cohorts and traces |
| Database saturation | Pool pending and lock waits increased | DB CPU still low; need query/lock inspection | Low–Medium | Check active sessions and queries |
| Provider timeout | Traces show upstream timeouts | Haven't matched provider request statuses | Medium | Query provider references |
| Telemetry pipeline lag | Dashboard ingest lag rising | Synthetic probes also failing | Low | Check independent sources |

### 11.1. Consistent confidence labels

A common convention:

- **Low:** single indirect signal or insufficient data.
- **Medium:** multiple aligned sources, yet competing hypotheses or coverage gaps remain.
- **High:** multiple independent sources confirm, scope and timeline match, and key alternatives have been tested.

This is a communication convention, not statistical probability. Always state underlying evidence and caveats alongside confidence labels.

### 11.2. Do not wait for root cause to scope impact

Teams can state "region A checkout is failing at 8%" with high confidence even while root cause stays unknown. Impact and cause are distinct conclusions, allowing impact-driven mitigation while investigation continues.

## 12. Team coordination and evidence tasking

Evidence gathering needs coordination so responders do not run redundant queries, mutate shared resources simultaneously, or publish conflicting conclusions.

### 12.1. Roles

- **Incident Commander (IC):** maintains goals, priorities, current scope, and escalation decisions.
- **Technical Lead:** coordinates hypotheses and technical investigation tracks.
- **Evidence/Scribe:** maintains timeline, evidence register, decision log, and data status.
- **Service Owner:** explains service semantics, SLIs, and dependencies.
- **Domain/Data Owner:** validates business impact, correctness, and reconciliation.
- **Security/Privacy:** guides handling when sensitive data or compromise indicators appear.
- **Operators/On-call:** run authorized queries/runbooks and report findings.

In small incidents, one person covers multiple roles. In major incidents, separate investigators from scribes and commanders so the timeline stays intact.

### 12.2. Clear collection tasking

Each work item should specify:

- Question to answer.
- Scope and time range.
- Sources to inspect.
- Accountable owner.
- Update deadline.
- Evidence to return.
- Whether actions carry side effects.

Example: "Database owner check lock waits and active sessions on region A cluster from 10:00–10:20 UTC using read-only queries only; return query references, timestamps, and coverage limits."

### 12.3. Shift handoffs

Handoffs must transfer:

- Current impact scope and unknowns.
- Timeline and estimated T0.
- Evidence register and accessible links.
- Hypotheses, confidence levels, and next investigative steps.
- Executed mitigations and outcomes.
- Active decisions/approvals.
- Remaining data reconciliation or backlogs.
- Owners and deadlines per item.

Do not just dump a long chat scroll. Incoming responders need current state, confirmed facts, and safe next actions.

## 13. Moving from evidence to containment/mitigation decisions

Evidence supports impact reduction. Weigh benefits and risks of every option.

| Action | Evidence needed beforehand | Risks to watch |
|---|---|---|
| Pause rollout | Version/cohort regression or guardrail breach | Keeps current fault active while capping spread |
| Rollback | Implicated version, schema/data compatibility, rollback plan | Rollback may not undo migrations |
| Disable feature | Feature flag scope, dependencies, fallback behavior | Workflows may enter degraded mode |
| Reduce producer/load | Arrival rates, queue age, downstream capacity | Impacts deadlines/tenant priorities |
| Scale workers | Processing bottleneck and downstream headroom | Can overload databases/providers |
| Failover | Health, replication lag, consistency, runbook | Split-brain, data loss, capacity mismatch |
| Replay/backfill | Commit state, idempotency, data window, dedup | Duplicate side effects or load spikes |
| Revoke credential | Identity, scope, compromise evidence, dependencies | May disrupt legitimate workloads |

Containment does not always require full root cause. However, high-impact actions require preconditions, approvers, and stop conditions per policy.

## 14. Verifying recovery and remaining scope

An alert resolving only proves its rule condition cleared—not that every workflow, dataset, or tenant recovered.

### 14.1. Recovery evidence

Verify:

- SLIs for availability, latency, completion, freshness, and correctness are back within guardrails.
- Signals hold over a sufficient window with representative samples.
- Queue backlogs and oldest ages have drained or have explicit owner plans.
- Pending/unknown transactions are reconciled.
- DLQs, retries, and duplicate counts are no longer abnormally rising.
- Dependencies, replicas, and resource capacities are stable.
- Previously affected regions/tenants/versions are re-verified.
- Telemetry pipelines are healthy and fresh data is arriving.

### 14.2. Separating technical recovery from business recovery

APIs may return HTTP 200 again while earlier transactions remain pending or reports still miss data. Track separately:

- Service restored: request path works again.
- Workflow restored: business processes complete accurately.
- Data reconciled: records checked/corrected per policy.
- Backlog cleared: queued work processed or triaged.
- Customer impact closed: residual impact handled or communicated.

### 14.3. Post-mitigation monitoring

Pick an observation window matched to traffic and SLOs. Watch for recurring errors, retry storms, reconnect storms, backlogs, and side effects. Do not close an incident the moment a metric touches green for one minute if the fault is cyclic or workloads have long latencies.

## 15. Practical example: checkout timeouts and unknown payment states

Suppose alerts report spiking checkout timeouts. Some clients receive timeouts, and it is unclear whether the payment provider committed those transactions.

### 15.1. Initial evidence

| Source | Observation | Meaning |
|---|---|---|
| Checkout SLI | Timeouts rising on `create_checkout` in region A | Confirms operation-level impact |
| Trace | Spans calling payment provider stall and time out | Dependency involved |
| Application logs | Requests have provider request refs without final responses | Transaction states may be unknown |
| Provider status | Some references succeeded on provider side | Cannot retry blindly as failed |
| Queue metrics | Payment reconciliation queue growing | Backlog requires tracking |
| Release events | New release deployed to one cohort before errors rose | Lead for comparison, not proof |

### 15.2. Scoping impact

- Service: checkout API and payment integration.
- Operation: `create_checkout`.
- Region: region A confirmed; region B must be checked independently.
- Version: new cohort shows higher timeout ratio than stable in the same window.
- Transactions: classify into success, failed, pending, and unknown using provider references.
- Users/tenants: report counts only from reconciled data; do not extrapolate from request counts.

### 15.3. Decisions and investigation

The IC can pause the rollout to prevent expanding the failing cohort. The payment owner reconciles provider references and idempotency keys; the application owner inspects traces, connection pools, and release diffs; the data owner verifies ledger state. Do not replay or re-charge `UNKNOWN` transactions prior to reconciliation.

### 15.4. Verifying recovery

Check checkout SLIs by region/version, payment completion, unknown transaction counts, reconciliation backlog, and duplicate-charge invariants. Only mark customer impact closed when affected transactions reach known states and exception handling has an owner.

## 16. Practical example: queue backlog after worker stall

A worker stops processing messages for 25 minutes. Dashboards show rising queue depth, though some messages may have processed right before the worker lost heartbeat.

Gather:

1. Consumer groups, partitions, and offsets at start time.
2. Arrival rates, processing rates, oldest message age, and DLQ counts.
3. Worker logs, restart events, and release versions.
4. Database/provider health and rate limits.
5. Execution ledgers or idempotency records for in-flight messages.
6. Business completion SLIs and message deadlines.

Scoping must distinguish unreceived messages, received-but-uncommitted messages, committed-but-unacked messages, and dead-lettered messages. When resuming consumers, rely on idempotency and checkpoints—never replay the entire queue just because depth is high.

## 17. Sample evidence register and impact assessment

The template below illustrates a reference structure for tracking evidence and scope during an incident.

```yaml
incident_assessment:
  incident_id: "INC-[identifier]"
  status: INVESTIGATING
  assessed_at: "[UTC timestamp]"
  coordinator: "[incident commander role/team]"
  timeline:
    first_observed_at: "[UTC timestamp or unknown]"
    alert_fired_at: "[UTC timestamp]"
    acknowledged_at: "[UTC timestamp]"
    impact_window_start: "[UTC timestamp]"
  impact:
    services:
      - service: checkout-api
        operations: [create_checkout]
        regions:
          - region-a
        versions:
          - "[affected version/cohort]"
        state: IMPACTED
        evidence_ids: [EV-001, EV-002]
    tenants:
      state: UNKNOWN
      count: null
      reason: "Tenant-level coverage not yet verified"
    data:
      state: AT_RISK
      categories: [pending_payment, unknown_payment]
  hypotheses:
    - id: H-001
      statement: "New release increases provider request latency"
      confidence: MEDIUM
      supporting_evidence: [EV-002, EV-003]
      missing_evidence: [provider_status_comparison]
      next_action: "Compare provider references by version and time window"
  decisions:
    - at: "[UTC timestamp]"
      action: "Pause rollout"
      authority: "[approver/IC role]"
      reason: "Canary SLI regression"
      expected_result: "Prevent expansion of affected cohort"
  recovery:
    service_restored: false
    data_reconciled: false
    backlog_cleared: false

evidence_register:
  - id: EV-001
    source: metrics
    reference: "[dashboard/query reference]"
    scope: "checkout-api / create_checkout / region-a"
    time_range: "[start,end] UTC"
    collected_at: "[UTC timestamp]"
    collected_by: "[actor/team]"
    limitation: "[sample/coverage/freshness limitation]"
    classification: "internal"
```

Never insert personal data, tokens, or sensitive payloads into templates. Use secure references to RBAC-protected evidence systems. Adjust statuses and fields to match the organization's incident management system.

## 18. Sample impact scope statement

A concise impact statement needs timestamps, scope, severity, evidence, and unknowns.

```text
Incident: INC-[id]
As of: [UTC timestamp]

Confirmed impact:
- Service/operation: [name]
- Region/version: [scope]
- Impact window: [start - current/end]
- User/workflow symptom: [observable outcome]
- Quantification: [count/rate + denominator + query reference]

Potentially impacted:
- [dependency/tenant/region] because [evidence or dependency relationship]

Confirmed unaffected:
- [scope] checked using [source and time window]

Unknown:
- [scope/data] because [telemetry or reconciliation gap]

Data integrity:
- [success/failed/pending/unknown/duplicate/inconsistent counts]

Current hypothesis:
- [statement + confidence + supporting/missing evidence]

Actions and decisions:
- [action, owner, timestamp, expected result]

Next update:
- [owner and time]
```

Impact statements must be updated whenever scope changes. Keep versions or update timestamps so stakeholders do not rely on stale numbers.

## 19. Runbook for evidence collection and impact scoping

### 19.1. Confirmation steps

1. Retrieve alert/incident ID, summary, severity, and detection time.
2. Confirm exact service, environment, and operation.
3. Verify telemetry freshness and independent sources.
4. Identify breached SLIs/guardrails and measurement windows.
5. Initialize the evidence register and timeline.

### 19.2. Scope expansion steps

1. Segment by region/zone, version/cohort, operation, and dependency.
2. Inspect tenant/workload classes using safe dimensions.
3. Correlate alert groups against metrics and request/workflow evidence.
4. Separate direct impact, potential impact, at-risk, and unknown scopes.
5. Check data correctness, pending/unknown transactions, and backlogs.
6. Compare change timelines and relevant failure domains.

### 19.3. Preservation and conclusion steps

1. Save required queries/references and snapshots.
2. Mask sensitive data and enforce access restrictions.
3. Log hypotheses, confidence levels, and missing evidence.
4. Update the impact statement and assign follow-up workstreams.
5. Log decisions before and after mitigation.
6. Verify SLIs, workflows, data, and backlogs upon recovery.
7. Hand off evidence and unknowns to the incoming shift.

## 20. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Relying on one dashboard | Misses other regions, tenants, or workflows | Cross-check multiple sources and segment data |
| Confusing telemetry gaps with healthy | Falsely concludes zero impact | Monitor freshness, dropped data, and synthetic probes |
| Using log samples to compute global rates | Biased sizing from sampling | Use aggregate metrics for rates; traces/logs for diagnostics |
| Omitting queries/time ranges | Evidence cannot be reproduced | Save queries, filters, timezones, and collected_at |
| Mixing event time and processing time | Distorts timelines and business windows | Track timestamp types separately |
| Treating latest change as root cause | Biased investigation | Log hypotheses and test alternative explanations |
| Counting alerts as impact scope | Overstates or understates affected services | Deduplicate by failure domain and verify SLIs |
| Calling unlogged tenants unaffected | Misses affected user segments | Mark unknown when coverage is insufficient |
| Retrying unknown transactions | Duplicate charges or side effects | Reconcile with provider/source of truth first |
| Restarting before preserving evidence | Loses process state and diagnostics | Capture volatile evidence first when safe |
| Posting raw payloads in chat | Leaks sensitive data | Mask and share secure references |
| Closing incidents when alerts clear | Workflows, backlogs, or data remain broken | Verify service, business, and data recovery separately |

## 21. ORR checklist for evidence and impact scoping

Reviewers must confirm:

1. On-call staff have access to needed metrics, logs, traces, events, audits, and business evidence.
2. Sources share consistent service/version/environment identities and timestamps.
3. Telemetry health, freshness, completeness, and sampling limits are observable.
4. Processes exist for creating timelines, evidence registers, and decision logs.
5. Rules exist to preserve data before restarts, failovers, replays, or rollbacks when safe.
6. Evidence is stored via references with appropriate RBAC, integrity, and retention.
7. Procedures for masking secrets, tokens, PII, and sensitive business data are clear.
8. Impact can be segmented by service, operation, region, tenant/workload class, version, and time window.
9. Impacted, at-risk, unknown, and confirmed-unaffected states are distinguished.
10. Dependency maps or inventories exist to evaluate blast radius.
11. Rates/counts include denominators, time ranges, queries, and sample caveats.
12. Processes exist to check data correctness, unknown transactions, duplicates, and reconciliation.
13. Hypotheses are tracked separately with evidence, confidence, and next checks.
14. Roles/owners exist for evidence collection, impact assessment, and handoffs.
15. Recovery is verified via SLIs, workflows, data, and backlogs—not alert states alone.
16. An incident drill proved on-call responders can collect evidence and present an impact statement.

Release-blocking gaps include: on-call unable to access critical evidence sources; undetected telemetry gaps; inability to distinguish unmonitored scopes from unaffected ones; no way to preserve evidence or verify unknown transactions; and sensitive data leaking into improper channels. Exceptions require authorized risk acceptance, mitigating controls, and expiration dates.

## 22. Completion criteria

Evidence collection and impact scoping are sufficient for operational decisions when the team can state:

- Which facts are confirmed and which sources prove them?
- Which detection, impact, change, and mitigation milestones appear on the timeline?
- Which services, operations, regions, tenants, versions, and data windows are affected?
- What is confirmed unaffected, what is merely at risk, and what remains unknown?
- Do figures carry denominators, queries, time ranges, and coverage limits?
- Which hypotheses are under test and what supports their confidence?
- Has evidence been preserved, access-controlled, and masked properly?
- What did mitigation change and how was the outcome measured?
- Which SLIs, workflows, data checks, and backlogs prove recovery?
- Can the incoming shift access everything and continue investigation seamlessly?

When evidence carries clear provenance, timestamps, scope, and caveats, teams make faster yet verifiable decisions. Accurate impact scoping focuses effort on the right services and users, prevents overlooking unknown data states, and provides a reliable foundation for containment, recovery, handoffs, and post-incident review.
