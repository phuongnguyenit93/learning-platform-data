# Retaining State Transition History for Investigation and Review

When an alert appears and disappears, its current state only tells you what is happening right now. It does not explain when the alert started, which steps it went through, who acknowledged it, whether notifications succeeded, whether it was silenced or inhibited, or when the incident closed. Storing only the latest state strips operations teams of the evidence needed to reconstruct timelines, locate delays in the alerting pipeline, and evaluate response quality.

In DEVOPS_ALERTING_STRATEGY, state transition history is part of alert lifecycle observability. Store structured transition events, link them to corresponding alerts, notifications, and incidents, guarantee ordering and uniqueness, and control access permissions and retention. This history supports incident investigation, postmortems, response-time measurement, and improving both SLOs and on-call processes.

## 1. Why Store Transition History?

A current-state record might show that an incident is `acknowledged` or an alert is `resolved`. Yet it cannot answer critical questions:

- When did the alert condition start evaluating true and transition to firing?
- When did Alertmanager receive the alert, which key grouped it, and which receiver was routed?
- Was the notification silenced, inhibited, or sent out?
- Which delivery attempts succeeded, which failed, and how many retries occurred?
- When did the provider accept the request, create the incident, and page the on-call responder?
- Who acknowledged, who escalated, who closed the incident, and why?
- Did the alert resolve before or after the incident closed?
- How long were users impacted, and at which step did detection or notification delivery lag?

Transition history lets you reconstruct the sequence of events chronologically instead of guessing from a final snapshot. It also separates related but independent lifecycles: alert rule state, notification state, and incident/on-call state.

## 2. Distinguishing State Snapshots from Event History

A **Snapshot** stores an object's current state. For example, an incident row has `status = acknowledged`, `assignee = team-checkout`, and `updated_at` as the latest update timestamp. Snapshots make reading current state fast.

**Event history** stores every change that occurred. For example: `incident.created`, `incident.assigned`, `incident.acknowledged`, `incident.escalated`, `incident.resolved`, and `incident.closed`. Each event is a distinct record that never overwrites prior events.

Both serve different needs and should be used together:

| Data | Purpose | Characteristics |
|---|---|---|
| Snapshot | Display latest status, filter open incident lists | Mutable as state changes |
| Event history | Reconstruct timelines, audit, compute durations, investigate | Append-only per policy; preserves prior transitions |
| Derived metrics | Evaluate operational trends like MTTA, MTTR, delivery latency | Computed from event history and related data |

Using only event history makes querying current status across millions of incidents expensive. Using only snapshots loses history and transition causes. A practical model stores events as the historical source of truth and updates snapshots/derived views for fast queries.

```mermaid
flowchart LR
    A[Alert rule / Alertmanager / On-call] --> B[Emit lifecycle event]
    B --> C[Validate schema and identity]
    C --> D[Append-only event history]
    D --> E[Projector / consumer]
    E --> F[Current state snapshot]
    E --> G[Operational metrics]
    D --> H[Incident timeline and audit]
    D --> I[Investigation / postmortem]
```

Event history should be durably written before or in the same transaction as critical state updates. If state changes without persisting its event, snapshots and history diverge.

## 3. Defining Object Types and States

Do not use a single `status` field for the entire alert lifecycle. Distinguish at least three entities:

| Entity | Example State Transitions | Meaning |
|---|---|---|
| Alert instance | `inactive → pending → firing → resolved` | Whether the measured condition is currently satisfied |
| Notification/group | `created → queued → sent`, or `suppressed`, `failed`, `retrying` | Whether the system sent a notification and how the receiver responded |
| Incident | `open → acknowledged → escalated → resolved → closed` | How humans/on-call teams are taking ownership and handling the outage |

Different systems name states differently. Record the raw source state emitted by each system and map it to a standardized internal state if reporting across multiple tools. Never discard raw source values when normalizing.

Good event history also captures non-state changes—such as `notification.retry_scheduled`, `silence.created`, `silence.expired`, `route.changed`, `assignee.changed`, or `runbook.opened`—when valuable for investigation. Record only meaningful actions from trusted sources; do not turn every UI click into an event without an operational purpose.

## 4. Designing the Lifecycle Event Schema

Every event needs an identity, target entity, change type, timestamps, producer source, and transition payload. A reference schema:

| Field | Meaning | Example |
|---|---|---|
| `event_id` | Unique event ID | UUID |
| `event_type` | Stable event category | `incident.acknowledged` |
| `aggregate_type` | Type of entity modified | `alert`, `notification`, `incident` |
| `aggregate_id` | Entity ID | `inc-8421` |
| `sequence` | Event order within one entity | `7` |
| `occurred_at` | When the action actually happened at source | UTC timestamp |
| `recorded_at` | When the history store persisted the event | UTC timestamp |
| `actor_type` / `actor_id` | Who or what performed the action | `user`, `oncall-user-17` |
| `source` | System emitting the event | `pager-service` |
| `previous_state` / `new_state` | State before and after transition | `open` → `acknowledged` |
| `correlation_id` | Links events within the same incident/flow | `inc-8421` |
| `causation_id` | Prior event or action that triggered this event | ID of preceding event |
| `idempotency_key` | Identifies replays of the same change | Producer-generated key |
| `schema_version` | Payload structure version | `1` |
| `payload` | Structured extra attributes | JSON object |

Example acknowledge event:

```json
{
  "event_id": "evt-7d4c9a",
  "event_type": "incident.acknowledged",
  "aggregate_type": "incident",
  "aggregate_id": "inc-8421",
  "sequence": 7,
  "occurred_at": "2026-12-01T10:03:00Z",
  "recorded_at": "2026-12-01T10:03:00.180Z",
  "actor_type": "user",
  "actor_id": "oncall-user-17",
  "source": "oncall-platform",
  "previous_state": "open",
  "new_state": "acknowledged",
  "correlation_id": "inc-8421",
  "causation_id": "evt-2a81bf",
  "idempotency_key": "inc-8421:ack:7",
  "schema_version": 1,
  "payload": {
    "team": "checkout-oncall",
    "ack_channel": "mobile"
  }
}
```

Not every event has a human actor. For automated transitions, `actor_type` can be `system` or a service name. When a field does not apply, represent it as null or omit it per agreed schema; avoid fake placeholder strings like `unknown` if doing so distorts semantics.

### Separating Core Fields from Extended Payloads

Fields used for filtering, joins, ordering, and audits should be strongly typed core columns. `payload` holds event-type-specific attributes. Never dump everything into an unstructured log string, which makes querying, schema validation, and duration calculations hard.

Never store passwords, API tokens, secrets, full payment details, or unnecessary personal data in event history. Actor IDs should be controlled internal identifiers; for broad reports, use roles or team names when identifying specific operators is unnecessary.

## 5. Timing, Ordering, and Late-Arriving Events

Each event should have at least two timestamps:

- `occurred_at`: when the event happened at the source.
- `recorded_at`: when the history store recorded the event.

The delta between them indicates approximate ingest latency, though it can include clock skew if source clocks are unsynchronized. Store UTC with explicit offsets; never store local timestamps without time zones.

Do not rely solely on timestamps to establish strict order. Multiple events can share identical timestamps, clocks across sources can drift, or older events can arrive late due to retries. Use a monotonically increasing per-aggregate `sequence` when producers support it. Without sequence numbers, combine version numbers, event IDs, and state-transition rules to detect conflicts.

Example: an incident moves `open → acknowledged` at sequence 7, then `acknowledged → resolved` at sequence 8. Due to a retry, sequence 7 arrives again after sequence 8. Consumers must recognize it as duplicate or stale and never roll a snapshot backward from `resolved` to `acknowledged`.

Processing rules should include:

1. Accept a new event when its ID is unseen and its sequence is valid.
2. Ignore replays with the same `event_id` or `idempotency_key`, while counting duplicates to monitor producer health.
3. Route events with sequences lower than the current processed state for inspection or mark them stale; never silently regress state.
4. Detect sequence gaps and attempt backfill from the source if supported.
5. When late events alter investigation findings, preserve existing history and append a compensating correction event; never silently overwrite historical records.

## 6. Ensuring Reliable Recording on State Updates

A common bug is updating a snapshot in the database and publishing an event to a message broker in two separate operations. If the snapshot update succeeds but event publishing fails, current state changes with no historical record. If publishing succeeds but the database transaction rolls back, consumers project a state that was never committed.

For high-reliability systems, consider the transactional outbox pattern:

1. Within the same database transaction, update the snapshot and insert the event into an outbox table.
2. A publisher reads unsent outbox rows and relays them to the broker or event store.
3. Once publishing is confirmed, mark the outbox row sent; if the publisher retries, consumers must be idempotent.
4. Monitor oldest unsent outbox row age, retry counts, and publish errors.

```mermaid
flowchart TD
    A[Receive state transition command] --> B[Database transaction]
    B --> C[Update snapshot]
    B --> D[Insert lifecycle event into outbox]
    C --> E[Commit same transaction]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker / event store]
    G --> H[Idempotent consumer]
    H --> I[Timeline and projections]
```

A transactional outbox does not guarantee exactly-once broker delivery; a publisher can double-send if it crashes after publishing but before marking the row sent. Therefore, event IDs, idempotency keys, and idempotent consumers remain essential.

## 7. Append-Only Storage for Event History

Event history should be stored append-only. Editing or deleting history requires privileged access, justification, and a separate audit trail per data policy. A simple relational schema might look like:

```sql
CREATE TABLE alert_lifecycle_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    sequence BIGINT,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_type TEXT,
    actor_id TEXT,
    source TEXT NOT NULL,
    previous_state TEXT,
    new_state TEXT,
    correlation_id TEXT,
    causation_id UUID,
    idempotency_key TEXT,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE UNIQUE INDEX alert_lifecycle_idempotency
    ON alert_lifecycle_events (source, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE INDEX alert_lifecycle_aggregate_timeline
    ON alert_lifecycle_events (aggregate_type, aggregate_id, sequence);

CREATE INDEX alert_lifecycle_recorded_time
    ON alert_lifecycle_events (recorded_at);
```

This is a reference PostgreSQL schema. Adjust ID types, partitioning, indexes, and uniqueness constraints to your actual event sources. If `sequence` is unique within an aggregate, you can add a unique constraint on `(aggregate_type, aggregate_id, sequence)` after verifying producers do not legitimately emit duplicate sequences.

At high event volume, partition by `recorded_at` or a suitable key to manage storage and query performance. Account for per-aggregate timeline queries, time-range reporting, and expired-partition archival/deletion costs. Never partition on high-cardinality keys like `event_id`.

## 8. Querying Timelines and Reconstructing State

To investigate an incident, query all events for that aggregate ordered by sequence:

```sql
SELECT
    sequence,
    event_type,
    occurred_at,
    recorded_at,
    actor_type,
    actor_id,
    previous_state,
    new_state,
    source,
    payload
FROM alert_lifecycle_events
WHERE aggregate_type = 'incident'
  AND aggregate_id = 'inc-8421'
ORDER BY sequence ASC, recorded_at ASC;
```

This query shows how the incident was created, assigned, acknowledged, escalated, and closed. `recorded_at` exposes events delayed into storage; `occurred_at` shows when the source reports the action happened.

To inspect failed notification deliveries over a time window:

```sql
SELECT
    aggregate_id AS notification_id,
    occurred_at,
    source,
    payload->>'receiver' AS receiver,
    payload->>'error_code' AS error_code,
    payload->>'attempt' AS attempt
FROM alert_lifecycle_events
WHERE aggregate_type = 'notification'
  AND event_type = 'notification.delivery_failed'
  AND occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-12-02 00:00:00+00'
ORDER BY occurred_at DESC;
```

Event names and payload fields in examples must match your actual schema. Avoid classifying failures via free-text error message wording when the system can emit stable `error_code` values.

### Reconstructing Current State

Snapshots can be updated incrementally by consumers processing valid events. To rebuild state from history, read events in sequence order and apply defined state transitions. Periodic snapshots (checkpoints) avoid replaying the entire history from the beginning.

During replay, consumers must distinguish original events, duplicates, and audited corrections. Never apply an older event over a newer snapshot merely because it arrived later in recording order.

## 9. Linking Alerts, Notifications, and Incidents

One outage can trigger multiple alert instances; Alertmanager may group them into one notification; an on-call platform may open one or multiple incidents depending on policy. Never collapse all entities under a single ID.

Keep separate identifiers:

- `alert_fingerprint` or alert instance ID: identifies an alert by labels.
- `group_key` or notification ID: identifies a notification group.
- `provider_message_id`: message ID at the external provider if available.
- `incident_id`: incident ID in the on-call system.
- `correlation_id`: key linking related events across the handling flow.
- `trace_id`: links to request traces if applicable.

Store mappings between IDs during integration. One notification can contain multiple alert fingerprints; one incident can receive multiple notification updates; one alert can fire and resolve across multiple cycles. Keep an `occurrence_id` or firing-cycle ID if you need to separate distinct firing/resolved cycles of the same fingerprint.

Do not assume a sent notification means an incident already exists. If a provider creates incidents asynchronously, mapping events may arrive later. Store `notification.accepted`, `incident.created`, and `incident.linked` separately to measure inter-system latency.

## 10. Using History to Evaluate Operational Quality

Event history enables calculating durations from concrete milestones. Common metrics:

| Metric | General Calculation | Meaning |
|---|---|---|
| Time to detect (TTD) | Alert firing time minus identified impact start time | Outage detection speed |
| Notification latency | Receiver/provider accepted time minus alert firing time | Notification pipeline delay |
| MTTA (Mean Time to Acknowledge) | Acknowledge time minus incident creation or page-sent time, per chosen definition | Ownership intake speed |
| Time to engage | Time responder starts action minus page-sent time | Delay from notification to hands-on action |
| MTTR (Mean Time to Resolve/Recover) | Recovery or resolved time minus impact start time, per agreed definition | Service restoration speed |
| Escalation rate | Escalated incidents divided by total incidents in scope | Routing quality and intake capacity |
| Delivery failure rate | Failed delivery attempts divided by total attempts | Notification pipeline reliability |

Organizations define MTTR differently: some measure to service restored, others to incident closure. Pick one consistent standard and store both `resolved_at` and `closed_at` when they differ. Never compare metrics across teams using incompatible time definitions.

Do not rely solely on averages. Percentiles like p50, p90, or p95 expose abnormally slow incidents hidden by the mean. Slice by severity, service, on-call shift, channel, or delivery failure cause to target improvements. When computing durations, handle missing milestones, late events, and clock skew; document which samples are excluded from reports.

## 11. Using Timelines for Investigation and Postmortems

During an incident, responders need one unified timeline built from all sources:

1. When user impact began or SLIs started degrading.
2. When the alert condition entered pending and firing.
3. When Alertmanager received, grouped, routed, silenced, or inhibited the alert.
4. Notification delivery attempts and receiver/provider responses.
5. When the incident was created, assigned, acknowledged, and escalated.
6. Mitigation actions such as rollbacks, traffic shifts, feature-flag toggles, or dependency restoration.
7. When SLIs recovered, the alert resolved, and the incident closed.

Timelines should distinguish observed facts from root-cause hypotheses. For instance, "deployment completed at 10:02" is an event; "deployment caused the errors" is a conclusion needing evidence from metrics, logs, traces, and impact scope. Retaining sources and correlation IDs lets reviewers trace back to original evidence.

Postmortems can use history to answer:

- Did the alert catch the right impact at the right severity?
- Did `for`, windows, grouping, or inhibition delay or hide notifications?
- Did receivers fail, did providers accept messages, and did on-call acknowledge on time?
- Did escalations reach the right backup responder?
- Did runbooks support the first action?
- Did the resolved condition reflect real recovery or merely missing data?
- Which change would most reduce detection time, delivery latency, or recovery time?

Never use event history to blame individuals solely for a slow acknowledgment. Examine shift schedules, notification reachability, page clarity, workload, permissions, and system conditions. The goal is improving processes and reliability—never creating incentives to hide or alter history.

## 12. Security, Access Control, and Retention

Event history can contain actor IDs, team names, incident details, dashboard links, and sensitive operational metadata. Apply least privilege:

- Grant read access to detailed history only to teams needing investigation or audit visibility.
- Allow only authenticated service identities from integrations to write events; block arbitrary client writes.
- Restrict history edits/deletes; audit every administrative action separately.
- Mask or strip tokens, secrets, personal data, and unnecessary payload fields before writing.
- Encrypt in transit and at rest per infrastructure standards.
- Set retention per operational, contractual, and compliance requirements; archive older records if long-term storage is required.
- Test backup/restore and event replay after recovery.

Do not retain full raw payloads forever. A policy might keep detailed events for the active investigation window, then archive or retain redacted metadata per regulations. Concrete retention periods must be decided by data owners and organizational policy.

## 13. Testing Completeness and Reliability of History

Testing must confirm not only that events are written, but that timelines reconstruct accurately:

1. **Valid state transitions:** generate alert pending, firing, resolved and incident open, acknowledged, escalated, closed; verify each change emits the right event.
2. **Event ID and idempotency:** replay the same event multiple times; verify states and duration metrics are not duplicated.
3. **Ordering:** deliver sequence 8 before sequence 7; verify snapshots do not regress and the out-of-order event is logged for handling.
4. **Disconnection:** pause the publisher or broker; verify the outbox holds events and delivers them upon recovery.
5. **Atomic updates:** simulate a failure between snapshot update and event recording; verify no state changes without matching history.
6. **ID mapping:** group multiple alerts into one notification and incident; verify IDs link properly without collapsing into one shared ID.
7. **Timestamps:** inject late events or clock skew; verify `occurred_at` and `recorded_at` stay distinct and timelines indicate data limits.
8. **Replay:** rebuild snapshots from event history and compare against current state.
9. **Access control:** verify unauthorized users cannot read sensitive payloads or alter/delete events.
10. **Retention/restore:** archive and restore a test slice of data; verify timelines and metrics remain queryable.
11. **Reporting:** compute MTTA, notification latency, and MTTR on a known set of incidents; manually cross-check timestamps.

After exercises, monitor missing events, duplicates, stale records, ingest lag, schema errors, sequence gaps, and consumer lag. These signals reflect the health of the history store itself; if event history stops working, auditability and investigation capability degrade too.

## 14. State Transition History Specification Template

Use this template when designing an event schema or integrating an alerting system:

```text
Entity: alert / notification / incident
Event producers:
List of valid event_type values and state transitions:
event_id and idempotency_key:
aggregate_id and sequence/version:
occurred_at and recorded_at:
actor_type / actor_id:
source and schema_version:
previous_state / new_state:
correlation_id / causation_id:
Linking alert fingerprint, group key, provider message ID, and incident ID:
Rules for duplicates, out-of-order, and late events:
Snapshot/projection and replay strategy:
Outbox or write-guarantee mechanism:
Metrics tracking event ingest, publish, and consumer lag:
Write permissions, read permissions, and change auditing:
Sensitive fields to strip or mask:
Retention, archival, backup, and restore:
Timeline queries and MTTA/MTTR reports:
Test scenarios and owner:
```

Before deploying to production, confirm every critical transition emits an identified, timestamped event; history is immutable; duplicates and out-of-order events cannot corrupt snapshots; IDs link alerts, notifications, and incidents; access and retention are governed; and timelines support both investigation and operational metrics. When history is complete and trustworthy, operations teams can explain not only what state an alert is in, but the full journey from detection through recovery.
