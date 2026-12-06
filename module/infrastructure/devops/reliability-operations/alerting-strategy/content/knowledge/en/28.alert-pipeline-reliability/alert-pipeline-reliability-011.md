# Handling Stale Notifications After System Recovery

In `DEVOPS_ALERTING_STRATEGY`, alerts must help responders understand current service state and choose the right action. However, a notification can linger in a queue, retry across multiple layers, or stall inside a notification provider. Once the service recovers, a stale firing notification can still hit a responder's phone or chat channel, pulling them into investigating an incident that no longer exists. The reverse is equally dangerous: a stale resolved notification arriving after a fresh outage begins can prematurely close an active incident.

Handling stale notifications means controlling event freshness end-to-end across the alert pipeline. The system must know which state an event describes, when it was observed, whether it still matches source state, and whether a newer state transition has superseded it. The goal is preventing mistimed pages while retaining actionable signals and preserving audit evidence.

## 1. Distinguishing Active Alerts, Queued Notifications, and Stale Notifications

An alert and a notification are separate entities:

- **Alert state** represents whether the monitored condition is pending, firing, or resolved at the source.
- **Notification event** is a message generated to carry alert state or details to a delivery channel.
- **Delivery attempt** is a single try dispatching a notification to chat, email, paging, or webhook.
- **Incident** is the response-coordination record; it may link multiple alerts and notifications.

An alert may already be resolved in Prometheus or Grafana while its firing notification still sits in a gateway queue. Conversely, a notification may deliver successfully while the provider response drops, triggering retries and duplicates. Never treat queue state or a single HTTP result as the current state of the service.

| Concept | Meaning | Handling |
|---|---|---|
| Firing alert | Source condition still holds or has not been confirmed ended | Assess impact, route, and deliver per severity |
| Queued notification | Event has not yet reached the target channel | Track queue age, retries, and freshness before sending |
| Stale notification | Event no longer reflects current state or was superseded by a newer transition | Revalidate, suppress, or convert into an accurate state update |
| Duplicate notification | Same state transition delivered multiple times | Deduplicate by fingerprint and event identity |
| Out-of-order notification | Older event arrives after a newer one | Compare state transition version/order; never overwrite newer state |
| Resolved alert | Source confirmed condition is no longer true | Update the same open alert/incident and notify resolved if policy requires |

An old notification is not automatically wrong. Suppose a database alert starts at 10:00, fires at 10:01, and reaches the responder at 10:08. If the database remains overloaded at 10:08, the notification still matters. Dropping alerts purely on age risks discarding actionable incidents.

## 2. Determining Event Freshness

Every event should carry enough metadata to establish identity, timing, and relative state ordering. An internal contract might include:

| Field | Purpose |
|---|---|
| `source` and `source_instance` | Identifies originating system and workspace/cluster |
| `fingerprint` | Stable alert identifier within a scope |
| `status` | State such as `firing` or `resolved` |
| `starts_at` | Timestamp when the condition began at the source |
| `ends_at` | End timestamp if supplied by source; interpreted per source contract |
| `observed_at` | Timestamp when the source or adapter confirmed this state |
| `received_at` | Timestamp when the gateway received the payload |
| `event_id` | Unique identifier for a state-transition event if provided by source |
| `sequence` or `generation` | Monotonically increasing counter per fingerprint if supported |
| `schema_version` | Payload schema version |

Not every protocol supplies `event_id` or `sequence`. When absent, gateways can generate intake IDs to deduplicate requests, though intake IDs do not prove source event ordering. Preserve source timestamps, account for clock skew, and query current source state whenever possible.

### 2.1. Never Confuse `starts_at`, `ends_at`, and `received_at`

- `starts_at` marks when the condition started; a long-running alert carries an old `starts_at` while still actively firing.
- `ends_at` reflects end timing per source contract. In some payloads, it holds an expected expiry or placeholder value while firing—never treat every non-empty `ends_at` as resolved.
- `received_at` is recorded by the gateway to measure transport lag and queue age.
- `observed_at` or event timestamp marks when the source observed/transitioned state. When unavailable from the source, mark it clearly as adapter observation time rather than masquerading as source origin time.

Normalize timestamps to UTC for storage and comparison. Track clock skew across sources, gateways, and workers. Never rely solely on receive order: a retried older event can arrive after a newer event.

### 2.2. Event Age and Delivery Latency

Compute these intervals:

\[
Age_{queue}=t_{now}-t_{received}
\]

\[
DeliveryLatency=t_{delivered}-t_{observed}
\]

\[
EventAge=t_{now}-t_{observed}
\]

These catch stalled queues or slow providers, yet cannot alone prove an alert expired. Event age is simply a trigger to verify current state—particularly once an alert exceeds the freshness threshold set for its notification tier.

## 3. Designing Freshness Policies and TTLs by Tier

A freshness policy determines whether an event sends immediately, needs revalidation first, or has expired for paging purposes. TTL (time to live) bounds how long an event can wait in the pipeline before exiting normal delivery. Base TTLs on alert purpose and severity rather than one global constant.

| Notification Class | Suggested Freshness Policy | When Overdue |
|---|---|---|
| Critical user-impact page | Prioritize immediate delivery; if delayed, verify source and incident state | Revalidate quickly; if still firing, page with delay context; if resolved, update instead of paging stale content |
| Shift-handled warning | Short freshness window aligned with internal SLA | Downgrade to digest/ticket update or suppress if recovered |
| Informational and digest | Batch periodically with longer TTL | Drop expired items or archive to historical logs |
| Resolved events | Must process to close state accurately; do not drop solely on age | Reconcile against latest state; never let an old resolved close a newer firing |
| Audit events | Retain per dedicated retention policy | Do not page; store history with accurate states and timestamps |

For instance, a platform might target tens of seconds for pages and hours for digests—these are illustrative examples. Derive real targets from delivery SLOs, urgency, queue drain times, and provider commitments.

**Notification TTL is not alert TTL.** A firing alert can persist for hours and still require periodic repeats per repeat policy. A notification event represents one specific transition that can expire in a queue; store and update alert state separately. Never erase alert state simply because one delivery attempt timed out.

## 4. Revalidating Delayed Events Before Dispatch

When a notification exceeds its freshness target, the gateway should check whether the source condition still holds. Authoritative state can come from the Alertmanager API, Grafana Alerting API, or a state store maintained from verified transitions—chosen to match your architecture and access controls.

Revalidation workflow:

1. Look up alert state by `source`, `source_instance`, and `fingerprint`.
2. Read the latest status, observation timestamp, and version/sequence if present.
3. If still firing with no newer transition, proceed with sending while noting start time and delivery delay.
4. If resolved, suppress the stale firing notification and update the existing incident/notification with recovery details.
5. If a newer firing or new generation shares the fingerprint, drop the old event rather than sending it as current state.
6. If the source is unreachable, apply degraded-mode policy: keep critical events in priority queues or route to responders labeled "state unverified"—never drop silently.

Do not mechanically query raw live metrics to verify every alert. Raw queries can return no-data during scrape hiccups, or show normal values while `keep_firing_for` keeps the alert active. Query authoritative alert state and respect source evaluation semantics; when relying on metrics, factor in telemetry health and distinguish zero from missing data.

### 4.1. Revalidation Outcomes

| Outcome | Action on Stale Notification |
|---|---|
| Still firing | Send per priority; attach detection time, send time, and delayed-delivery tag |
| Already resolved | Do not page stale firing content; update incident and send resolved if needed |
| Newer firing generation exists | Drop older copy from delivery path; keep latest generation as current state |
| Source unreachable | Bounded retry on revalidation; keep critical in priority flow and alert on pipeline |
| Unknown or conflicting state | Move to quarantine/triage; never assume recovery automatically |

## 5. Managing Queues to Prevent Obsolete Sends

Queues are where notifications most often go stale when emission outpaces delivery or providers throttle. Store `fingerprint`, status, `observed_at`, `received_at`, `expires_at`, attempt count, priority, and version/generation key per message.

### 5.1. Checking Age and Expiry

Workers inspect `expires_at` prior to delivery. Once expired, workers route messages to revalidation or `expired` status rather than sending straight to recipients. For still-firing critical alerts, revalidation can construct a fresh notification reflecting current state rather than emitting stale text.

Pseudo-code:

~~~text
process(message):
    if already_processed(message.event_id):
        acknowledge_queue_message()
        return

    state = load_latest_state(message.source, message.fingerprint)

    if message.is_older_than(state):
        record_as_superseded(message)
        acknowledge_queue_message()
        return

    if now() > message.expires_at:
        current = revalidate_source(message.fingerprint)
        if current == FIRING:
            deliver_current_state_with_delay_context(current)
        elif current == RESOLVED:
            reconcile_incident_as_resolved(current)
        else:
            move_to_bounded_review_queue(message)
        acknowledge_queue_message()
        return

    deliver_idempotently(message)
    acknowledge_queue_message()
~~~

This illustrates logic rather than runnable code. `is_older_than` must rely on sequence/generation or defined ordering rules; naive timestamp comparisons must account for clock skew and unsynchronized sources.

### 5.2. Queue Priority and Isolation

- Separate queues or priority lanes so digests and informational notices never block critical pages.
- Cap retries using exponential backoff with jitter; never keep retrying expired notifications.
- Route malformed payloads or unrecoverable errors to a dead-letter queue.
- Apply per-fingerprint queue compaction if supported: when firing then resolved arrive before dispatch, send only the latest notification state while preserving both events in history.
- Maintain separate audit logs so compaction never erases evidence.
- Monitor oldest message age, queue depth, expired count, superseded count, and revalidation failures.

Do not compact messages solely because they share a service. A critical database alert and a critical regional connectivity alert may demand separate actions. Scope compaction keys to alert/incident and generation.

## 6. Handling Out-of-Order Firing and Resolved Events

Distributed pipelines can deliver events out of creation order. Example:

- Generation 7 firing emits at 10:00 yet stalls in retries.
- Generation 7 resolved emits at 10:03 and hits the gateway at 10:04.
- Generation 8 firing starts at 10:05 and arrives at 10:06.
- Retried generation 7 firing arrives at 10:08.

If workers simply apply state in arrival order, the stale 10:08 firing reopens or corrupts an incident already in generation 8. Enforce a state machine and event ordering to prevent this.

### 6.1. Per-Fingerprint State Machine

A clean model:

~~~mermaid
stateDiagram-v2
    [*] --> Firing: firing generation N
    Firing --> Resolved: resolved generation N
    Resolved --> Firing: firing generation N+1
    Firing --> Firing: same-generation update
    Resolved --> Resolved: duplicate resolved
~~~

Store current generation, current status, transition timestamp, and authoritative source per fingerprint. Accept transitions only for the current or newer generation per ordering rules. Mark older events `superseded`; deduplicate identical event IDs.

When sources omit generations, gateways can increment a generation upon observing new state transitions while binding all retries to the same event identity. Never increment generations merely because the same firing was resent.

### 6.2. Never Let Old Resolved Events Close New Firings

A resolved event may close only the alert/incident it belongs to. Once a fresh firing opens a higher generation, resolved events from older generations are logged historically without mutating live state. Likewise, late stale firings must never reopen closed generations.

For multi-alert incidents, one resolved alert removes only that alert from the incident. Close the whole incident only when incident closure criteria are met—for example, zero critical alerts remain firing and the coordinator confirms recovery. Never auto-close an entire incident just because one constituent alert resolved.

## 7. Integrating with Prometheus, Alertmanager, and Grafana Alerting

### 7.1. Prometheus Rules

Prometheus uses `for` to require sustained conditions before firing. `keep_firing_for` (if supported by your version) holds an alert firing briefly after conditions clear to dampen flapping. That is source-level state smoothing; it does not replace freshness controls in queues or gateways.

Example:

~~~yaml
groups:
  - name: service-slo
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          sum by (service, cluster) (
            rate(http_requests_total{service="checkout",status=~"5.."}[5m])
          )
          /
          clamp_min(
            sum by (service, cluster) (
              rate(http_requests_total{service="checkout"}[5m])
            ),
            0.001
          ) > 0.02
        for: 5m
        keep_firing_for: 2m
        labels:
          severity: page
          team: commerce
        annotations:
          summary: "Checkout error rate exceeded threshold"
          runbook_url: "https://runbooks.example.invalid/checkout/errors"
~~~

This illustrates syntax and state flow; verify `keep_firing_for` support in your Prometheus version along with metric names, labels, thresholds, and windows. Never abuse `keep_firing_for` to mask persistent faults or delay resolution unduly; size hold windows around actual noise patterns and recovery verification needs.

### 7.2. Alertmanager Webhooks

When gateways track incident lifecycles, webhook receivers must transmit resolved events:

~~~yaml
receivers:
  - name: alert-pipeline
    webhook_configs:
      - url: https://alerts-gateway.example.invalid/v1/alertmanager
        send_resolved: true
~~~

The URL is a placeholder. Alertmanager payloads include a group-level `status` plus per-alert `status` fields; gateways must inspect individual alerts, `fingerprint`, `startsAt`, `endsAt`, `labels`, and `annotations`. Never read only the group status and apply it blindly to every alert inside the group.

### 7.3. Grafana Alerting

Grafana Alerting uses states such as Normal, Pending, Alerting, and Recovering depending on rule type, configuration, and version. Notification policies, grouping, and repeat intervals govern dispatch; contact points handle delivery. Inspect live payloads and integration semantics before mapping states into internal schemas.

Returning to Normal can emit resolved notifications per config. Gateways must preserve fingerprints and matching labels to update the right incidents rather than assuming Grafana field names match Alertmanager verbatim.

## 8. Runbook When Responders Receive Post-Recovery Notifications

1. **Identify alert and timing.** Capture alert name, fingerprint, source, `starts_at`, `observed_at`, `received_at`, channel arrival time, and linked incident.
2. **Verify current source state.** Check whether the alert is still firing, whether a newer resolved exists, and whether telemetry is flowing normally.
3. **Inspect the delivery path.** Check queue age, retry counts, provider latency, rate limits, gateway outages, and dead-letter queues.
4. **Check event ordering.** Look for inverted firing/resolved arrivals, duplicates, or newer generations.
5. **Update the incident.** If already recovered, note the delayed notification, link the resolved event, and close per incident procedure without re-running recovery actions.
6. **If still firing, treat as an active incident.** Inform responders with explicit `delivery delayed` context, event age, and latest source state.
7. **Fix pipeline root causes.** Review queue capacity, retry policies, provider limits, worker concurrency, and freshness targets.
8. **Confirm backlog drains cleanly.** Watch queues and incident states until pending events drain or move properly to audit/DLQ.

Responders should never execute restarts or rollbacks solely from stale notification text. Open live dashboards and runbooks to confirm present state before taking impactful action.

## 9. Measuring Stale Notifications

Track freshness as a pipeline SLI:

| Metric | Meaning |
|---|---|
| Notification age at delivery | Age of event upon channel arrival |
| Queue oldest age | Age of oldest waiting message |
| Expired notification count | Notifications exceeding TTL |
| Superseded event count | Stale events replaced by newer states |
| Stale firing suppressed | Old firings suppressed after revalidation found resolved |
| Revalidation success/failure | Ability to verify source state prior to sending |
| Out-of-order event count | Events arriving out of state sequence |
| Duplicate event count | Redundant deliveries deduplicated |
| Late resolved count | Resolved events arriving after incident update or closure |
| Delivery latency p95/p99 | Upper-tail delivery latency |

Segment by source, severity, destination, and notification type. Keep fingerprints, request IDs, and event IDs out of metric labels to prevent cardinality spikes; store them in structured logs or traces.

Alert on the pipeline itself whenever oldest message age breaches targets, expired counts jump, revalidation fails, out-of-order counts rise, or critical notifications lag—backed by an independent watchdog path when the pipeline cannot self-alert.

## 10. Testing Recovery and Delayed-Delivery Scenarios

End-to-end tests must cover services recovering while notifications wait in queues or retry loops:

| Scenario | Expected Outcome |
|---|---|
| Both firing and resolved queued before worker runs | Stale firing superseded or revalidated; incident closes cleanly with zero stale pages |
| Delayed firing while source remains firing | Alert delivers with delay context; never dropped purely on age |
| Resolved arrives before firing due to retries | Stale firing does not reopen resolved state |
| New firing generation after old resolved | Old resolved does not close new generation |
| Identical event delivered repeatedly | Deduplicated by event identity/fingerprint and state |
| Source unreachable during revalidation | Critical kept in priority flow or routed to triage; pipeline alerted |
| Lost telemetry post-recovery | No data never treated as proof of resolved |
| Provider rate-limited or down | Bounded queues and retries; freshness measured and revalidated pre-send |
| One alert in group resolves while another stays firing | Only resolved alert updates; firing alert stays active |
| Clock skew between source and gateway | Skew detected; ordering never driven solely by `received_at` |
| Dead-letter queue replay | Idempotency prevents duplicate incidents or pages |

Use `promtool` unit tests on Prometheus rules to verify pending, firing, and resolved timing, then test webhook receivers and gateways with captured payloads. Test suites must exercise both rule state and queue/webhook ordering, as rule tests alone cannot catch queue or ordering bugs.

## 11. Example: Database Recovers Before Page Ships

At 09:00, a database connection-saturation alert fires. Alertmanager posts a webhook to the gateway, yet workers are rate-limited by the paging provider. The message sits queued until 09:07. Meanwhile, the database team adds capacity and the alert resolves at 09:04, with the resolved webhook reaching the gateway at 09:05.

When a worker picks up the stale firing message at 09:07, it checks the fingerprint and sees the latest state is resolved. The gateway marks the stale firing `superseded`, updates the open incident with the 09:04 recovery time, and suppresses the obsolete page. If responders already received an earlier notice, the gateway emits a resolved update per policy while retaining full detection, intake, and suppression timestamps in the audit log.

Suppose the database saturates again at 09:10. That starts a fresh generation. A new alert opens and pages based on current state; the prior generation's resolved event cannot close the new incident. This prevents stale alerts from confusing responders while ensuring real recurrences still page.

## 12. Design and Operations Checklist

- [ ] Alert state, notification event, delivery attempt, and incident are treated distinctly.
- [ ] Every event carries a stable fingerprint plus explicit source/receive timestamps.
- [ ] Event identities or generations exist for deduplication and out-of-order handling.
- [ ] Freshness targets and TTLs are tuned by severity, purpose, and delivery SLOs.
- [ ] Overdue notifications revalidate source state; high age alone never implies resolved.
- [ ] Still-active firings still deliver tagged with delivery-delay context.
- [ ] Resolved events update exact fingerprints/generations without closing newer firings.
- [ ] Queues enforce priorities, bounded retries, backoff, safe compaction, and DLQs.
- [ ] Audit trails retain expired and superseded events.
- [ ] No-data, telemetry loss, and unknown states are never interpreted as recovery.
- [ ] Metrics track queue age, expiries, supersessions, revalidations, and out-of-order events.
- [ ] In-queue recoveries, inverted order, duplicates, clock skew, and provider outages have been tested.
- [ ] Runbooks instruct responders to verify live state before taking action.

Notifications should reach responders only when they reflect active attention-worthy conditions or essential recovery updates. Freshness policies, revalidation, state ordering, and audit trails enable pipelines to handle both delayed events and recurring incidents accurately, protecting responder trust in alerts.
