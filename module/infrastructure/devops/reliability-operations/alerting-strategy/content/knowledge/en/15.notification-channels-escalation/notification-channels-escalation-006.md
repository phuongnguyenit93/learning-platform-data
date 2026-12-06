# Handling Duplicate, Late, and Out-of-Order Webhooks

Webhooks let an alerting system dispatch events to paging providers, chat tools, ticketing systems, or incident management platforms. However, networks can time out after the receiver has already finished processing; providers can resend the same event; retries can arrive late; and two events for the same incident can arrive out of creation order. If a consumer treats every incoming request as a brand-new event, one page can spawn multiple incidents, one ticket can be duplicated, or a stale resolved event can overwrite a fresh firing state.

In `DEVOPS_ALERTING_STRATEGY`, webhook receivers must tolerate duplicate, delayed, and out-of-order deliveries. This lesson covers establishing event identity, idempotent handling, safe delivery acknowledgement, version/sequence ordering, handling late events and replays, and observing and testing the entire path.

## 1. Never Assume a Webhook Arrives Only Once

Many webhook systems use at-least-once delivery or retry whenever they do not receive a response they consider successful. That means a consumer can receive the exact same event multiple times.

A common scenario:

1. The provider sends an `incident.created` webhook.
2. The consumer receives the request and creates the incident in its database.
3. The consumer sends an HTTP response, but the connection drops before the provider receives it.
4. The provider assumes the attempt failed and retries the same event.
5. The consumer receives the event again and risks creating a second incident.

The consumer cannot infer that "the request was resent" means "the prior attempt went unprocessed." Conversely, two arriving requests do not necessarily represent two distinct business events.

Design around these assumptions:

- One event may be delivered multiple times.
- Events may arrive after a substantial delay.
- Events for the same incident may arrive out of order.
- The sender may retry after a timeout even though the consumer already committed data.
- Manual replays may resend old events hours or days later.
- An HTTP response and business processing outcomes are two separate things.

Some providers offer specific guarantees or behavior around ordering, retry windows, and retryable HTTP codes. Read your specific provider's contract; never apply one blanket assumption to all webhooks.

## 2. Distinguish Event, Delivery Attempt, and Notification

Three concepts must be separated:

- **Event:** A business occurrence that happened, such as `alert.firing`, `alert.resolved`, or `incident.acknowledged`.
- **Delivery attempt:** One attempt by the sender to deliver an event to an endpoint. A single event can have many attempts.
- **Notification:** What a human receives via page, SMS, email, or chat. One event may generate multiple notifications per policy, or multiple events may be grouped into one notification.

For example, an `alert.firing` webhook might be sent three times because the first two timed out. That is still one event with three delivery attempts. If every attempt spawns a new page, the consumer has conflated the event with the delivery attempt.

Conversely, two events with identical payloads are not necessarily duplicates. Two distinct alerts can share `status="firing"`, the same service, and the same severity while having different fingerprints or incident generations. Never deduplicate solely by hashing the whole payload or comparing message text.

## 3. Design an Event Envelope with Stable Identity

An event envelope should include enough fields to identify the event and place it in the right stream:

```json
{
  "event_id": "evt_01J9X7K8M2",
  "event_type": "alert.firing",
  "aggregate_id": "incident_checkout_ap-southeast-1_42",
  "aggregate_version": 7,
  "occurred_at": "2026-12-01T10:24:31.842Z",
  "sent_at": "2026-12-01T10:24:32.010Z",
  "schema_version": "1.0",
  "data": {
    "service": "checkout",
    "region": "ap-southeast-1",
    "severity": "critical",
    "fingerprint": "f4b7..."
  }
}
```

Meanings:

- `event_id`: Unique identifier, stable across retries of the same event.
- `event_type`: Event type and state-transition meaning.
- `aggregate_id`: Entity with its own ordering, such as an incident, alert fingerprint, or ticket.
- `aggregate_version`: Monotonically increasing sequence within an aggregate, if supported by the sender.
- `occurred_at`: Timestamp when the event actually happened according to the sender.
- `sent_at`: Timestamp when the sender emitted the delivery attempt or event.
- `schema_version`: Payload schema version.
- `data`: Business payload.

These field names and structure are a design pattern, not a mandatory schema for Alertmanager or every paging provider. When receiving a provider webhook, map the raw payload into an internal envelope without losing source-supplied event IDs, fingerprints, timestamps, and versions.

If the provider omits an `event_id`, identify a stable key under their contract—such as delivery ID, incident ID combined with sequence, or alert fingerprint plus state/generation. Never use the consumer's request-receipt timestamp as an event ID because every retry has a different arrival time.

## 4. Build Properly Scoped Idempotency Keys

Idempotency means processing the same event multiple times yields the same business outcome as processing it once. An idempotency key must identify one exact event without accidentally merging two distinct events.

Priority order:

1. Immutable event ID issued by the sender and preserved across retries.
2. Delivery/event ID specified in the provider's webhook contract.
3. Composite key from aggregate ID and unique sequence/version.
4. Explicitly engineered business key when the provider offers no reliable ID.

Example composite keys:

```text
idempotency_key = provider + event_id
```

Or if the source supplies per-incident sequences:

```text
idempotency_key = provider + aggregate_id + aggregate_version
```

Never rely solely on `alertname + service + status` if an incident can fire repeatedly across different generations. An alert can resolve and later refire; those two cycles must remain distinct.

Never use a raw payload hash as the default key. Payloads can include send timestamps, varying JSON key order, or metadata that changes between retries. Conversely, two independent events can carry identical bodies. Use a payload hash only if the source contract guarantees the hashed fields are immutable and uniquely distinguish events.

## 5. Persist Idempotency Durably and Handle Concurrency

In-memory deduplication inside one process is unreliable. When the process restarts, runs multiple replicas, or receives two concurrent retries, both requests may independently conclude the event has not been processed.

An inbox table can record accepted events:

```sql
CREATE TABLE webhook_inbox (
    provider          VARCHAR(80)  NOT NULL,
    event_id          VARCHAR(200) NOT NULL,
    aggregate_id      VARCHAR(200),
    aggregate_version BIGINT,
    event_type        VARCHAR(120) NOT NULL,
    payload_hash      VARCHAR(128) NOT NULL,
    received_at       TIMESTAMP NOT NULL,
    processed_at      TIMESTAMP,
    processing_status VARCHAR(24) NOT NULL,
    PRIMARY KEY (provider, event_id)
);
```

The unique primary key prevents two concurrent requests from registering the same event. The handling flow should be transactional:

1. Verify signature and validate payload.
2. Begin transaction.
3. Insert `(provider, event_id)` into the inbox.
4. If the key already exists, log duplicate delivery and skip repeating side effects.
5. If insert succeeds, enqueue the event internally or update business state within the same transaction.
6. Commit transaction.
7. Return success response only after the event is durably persisted per receiver contract.

If a duplicate key arrives with a different payload hash, do not silently treat it as a normal duplicate. That can indicate a sender reusing event IDs, a mapping bug, or data corruption. Log the anomaly, preserve evidence, and route it for investigation.

## 6. ACK Only After Durable Persistence

HTTP 2xx normally signals to the sender that the receiver accepted the request, though exact semantics depend on the integration contract. If the receiver returns 2xx before persisting the event and crashes immediately after, the sender may stop retrying while the event is lost.

Safe principles:

- Return 2xx only after the event is durably saved or placed in a durable queue.
- Do not hold the request open while executing slow work like sending SMS, creating multiple tickets, or calling downstream dependencies.
- Process side effects asynchronously from the inbox/queue with internal retries.
- When durable persistence fails, return an error code aligned with the provider's retry policy.

HTTP codes do not carry identical retry semantics across all providers. Many senders retry on timeouts or 5xx; 4xx is usually treated as non-retryable, though 408, 409, 425, or 429 may have special rules. Confirm provider docs before choosing response codes. When returning 429 or 503, verify whether the provider honors `Retry-After`.

Never return 2xx solely because JSON parsed cleanly if the event has not been saved and the receiver lacks recovery. Nor return 500 for a duplicate that was already processed successfully: that only forces useless retries from the sender.

## 7. Distinguish Delivery Duplicates from Business Duplicates

A delivery duplicate is the same event sent again. A business duplicate is two distinct events requesting the same action that could produce duplicate outcomes—such as two `incident.created` events with different IDs yet the same incident key due to a sender bug.

Handle these two layers separately:

- Inbox idempotency blocks the same event ID from executing more than once.
- Unique constraints or business keys prevent creating two incidents/tickets for the same business entity.
- Reconciliation detects duplicated data created before dedup policies took effect.

For example, distinct event IDs sharing the same `provider_incident_id` may be two valid status updates for one incident. Do not drop the second event just because the incident ID matches; update state according to version or sequence.

## 8. Handle Out-of-Order Events Using Version or Sequence

Arrival order does not guarantee occurrence order. For example:

1. `alert.firing`, version 10 occurs at 10:00:00.
2. `alert.resolved`, version 11 occurs at 10:05:00.
3. Network delays version 10; the receiver gets version 11 first.
4. Version 10 arrives late afterward.

If the consumer simply applies whichever event arrives last, state can revert from resolved back to firing. Compare versions within the same aggregate:

```text
if incoming.version <= stored.version:
    mark as stale_or_duplicate
    do not overwrite current state
else:
    apply transition
    stored.version = incoming.version
```

This rule assumes versions increase monotonically and are never reused within an aggregate. If a version gap appears—say stored is 10 and incoming is 13—events 11 and 12 may be missing. The consumer must decide whether to apply a snapshot at version 13 immediately or wait/reconcile to recover missing transitions.

If the provider supplies no sequence/version, source timestamps combined with state-transition rules can help, though timestamps are imperfect ordering keys. Sender clocks can drift, timestamp resolution can be coarse, and two events can share a timestamp. Whenever possible, request sequences from the provider or fetch current state via the source API.

## 9. Never Use Receipt Timestamps for Business Ordering

Consumers typically observe at least three timestamps:

- `occurred_at`: When the event originated at the source.
- `sent_at`: When the sender emitted the event or attempt.
- `received_at`: When the receiver accepted the request.

`received_at` helps measure network delay and processing lag, but does not reflect occurrence order. An older event retried later can arrive after a newer event. `occurred_at` helps build timelines yet remains vulnerable to clock skew.

Store these timestamps separately with explicit timezones/offsets. Never overwrite `occurred_at` with receipt time. When displaying incident timelines, order by sequence if the source offers reliable sequencing; use timestamps for presentation and investigation while preserving metadata on timestamp provenance.

## 10. Build a State Machine That Blocks Backward Transitions

For alerts/incidents, not every arriving event should be allowed to overwrite current state. Model valid states and allowed transitions explicitly.

Simple state machine example:

```text
                 +-----------+
                 |  FIRING   |
                 +-----------+
                   |       ^
          resolved |       | new generation fires
                   v       |
                 +-----------+
                 | RESOLVED  |
                 +-----------+
```

In practice, an alert can resolve and later refire. Thus a generation/incident ID or new sequence is required to separate cycles. A late `resolved` event from an older cycle must never close a new generation.

A data model might track:

- `fingerprint`: Stable alert identity from its label set.
- `generation_id`: A specific firing/resolved cycle.
- `version`: Event order within the generation or aggregate.
- `state`: Pending, firing, resolved, or separate incident status.
- `last_event_id`: Last applied event.
- `last_occurred_at`: Source timestamp of the last applied event.

Never conflate alert state with incident state. An alert can resolve while its incident remains open for post-incident follow-up. Conversely, a coordinator may close an incident even if a secondary alert lingers due to faulty telemetry; that requires clear policy and an audit trail.

## 11. Handling Late Events

A late-arriving event is not automatically useless. It can enrich timelines, prove an outage started earlier, or show a component recovered before the receiver knew.

Classify them:

- **Late but newer:** Event carries a higher version than current state, simply delayed by network/retries. Apply if the transition remains valid.
- **Stale:** Event carries a version less than or equal to the applied version. Record the trail without overwriting newer state.
- **Out-of-order with gap:** Newer version but missing one or more intermediate versions. Buffer briefly or fetch a snapshot from the source.
- **Post-retention replay:** Old event resent after dedup records expired. Verify business keys and current state before any side effects.
- **Unapplicable event:** Aggregate was deleted, closed, or superseded by a new generation. Audit and send to reconciliation/dead-letter per policy.

Never discard every late event purely on timestamp age. Old events can be vital evidence for audits or post-incident reviews. Separate historical event logging from mutating current state.

## 12. Buffer and Process Sequentially per Aggregate

When event order matters, process sequentially within a single aggregate—such as one incident ID or alert fingerprint/generation. You can partition queues by `aggregate_id` so events for the same aggregate hit the same partition in enqueue order.

However, partitioning preserves only queue-enqueue order; if the sender dispatched events out of order, the queue cannot restore source order on its own. Consumers still need versions/sequences to catch stale events and gaps.

When receiving version 13 while stored version is 10:

1. Record event 13 in the inbox.
2. Flag the aggregate as having a version gap.
3. If policy demands strict ordering, buffer the event briefly waiting for versions 11 and 12.
4. On timeout, query the source API for a fresh snapshot or replay missing events.
5. Apply the snapshot/version 13 consistently.
6. Log gap reconciliation and resume processing.

Never buffer indefinitely. Enforce timeouts, capacity caps, and a dead-letter/reconciliation path so one missing event cannot wedge an aggregate forever.

## 13. Retries, Backoff, and Dead-Letter Queues

Retries recover transient faults yet can also cause bursts or extend latency. Receivers and senders must align policies:

- Retry transient errors such as timeouts, connection failures, and selected 5xx codes.
- Use exponential backoff with jitter to avoid synchronized retries.
- Cap retry attempts or duration per contract.
- Honor `Retry-After` if supported by the provider.
- Never infinitely retry schema errors or invalid signatures.
- Route unprocessable events to a dead-letter queue (DLQ) with reason and metadata.
- Maintain a DLQ replay procedure after fixes, with idempotency still enabled.

Illustrative backoff schedule: 1s, 2s, 4s, 8s, 16s, plus random jitter and an upper cap. This schedule is not mandatory; senders/providers may use different curves. Never retry inside the receiver while also asking the sender to retry without coordination, as that multiplies execution counts.

## 14. Safe Replay and Deduplication Retention

Replays help when consumers fail or when recovering DLQ events. However, replays can happen after initial dedup records have been purged.

Size inbox/dedup retention around:

- Maximum provider retry window.
- Timeframe within which operators may replay events.
- Audit requirements and incident retention periods.
- Risk of an old event causing irreversible side effects.

If inbox records must be pruned after a deadline, retain business-level idempotency or state checks before triggering side effects. You can keep compact tombstones of processed event IDs long-term if storage allows.

Replays should log actor, reason, event range, environment, and outcome. Avoid ad-hoc production replays from arbitrary files without signature/source checks and strict scoping.

## 15. Transactional Inbox and Outbox for Side Effects

When webhook handling must update a database and then emit downstream events or notifications, use the inbox/outbox pattern:

1. Write the event into the inbox with a unique key.
2. In the same transaction, update business state and write an outbox record for required side effects.
3. Commit the transaction.
4. A worker reads the outbox, dispatches the side effect, and marks it sent.
5. If the worker crashes after sending but before marking, a retry may resend; downstream systems must also accept idempotency keys.

This pattern does not yield end-to-end exactly-once delivery across multiple systems. It achieves durable, idempotent handling at every boundary. Each downstream target needs its own event ID or idempotency key to prevent duplicate side effects.

## 16. Secure Webhooks Before Processing

Never process an event merely because a request hit the right URL. Before writing to the inbox or running side effects:

- Verify HMAC signatures or the provider-mandated authentication over the raw request body.
- Use constant-time signature comparison where supported by your library.
- Validate signing timestamps and bound the replay window per contract.
- Enforce TLS and rotate secrets regularly.
- Validate content type, body size, schema, and version.
- Apply rate limits and concurrency caps.
- Never log secrets, tokens, or full sensitive payloads.
- Separate authentication errors from transient processing errors to avoid pointless retries.

A valid signature proves the sender identity under the agreed scheme, yet does not prevent duplicates or valid-signature replays of old events. Idempotency and freshness/sequence checks remain mandatory.

## 17. Observing Duplicates, Late, and Out-of-Order Events

Receivers need metrics and logs to expose delivery quality. Useful metrics:

| Metric | Meaning |
|---|---|
| `webhook_delivery_attempts_total` | Total requests received, broken down by provider and outcome |
| `webhook_duplicate_events_total` | Count of event IDs already processed earlier |
| `webhook_stale_events_total` | Count of events older than current state version |
| `webhook_late_events_total` | Count of events arriving past defined operational latency thresholds |
| `webhook_version_gap_total` | Count of detected missing sequence/version gaps |
| `webhook_processing_duration_seconds` | Event processing latency |
| `webhook_ack_failures_total` | Requests that could not be durably accepted |
| `webhook_dlq_events` | Events awaiting investigation or replay in DLQ |

Keep metric labels low-cardinality, such as `provider`, `event_type`, `result`, and `environment`. Never put `event_id`, `aggregate_id`, or request IDs into metric labels; keep those in structured logs or traces.

Logs should include `event_id`, `aggregate_id`, `aggregate_version`, `delivery_attempt`, `occurred_at`, `received_at`, `processing_status`, and correlation IDs. Mask or strip sensitive data before logging.

## 18. Testing Delivery Scenarios

Test suites should cover at minimum:

1. **Sequential duplicates:** Send the same event ID twice; only one business side effect occurs.
2. **Concurrent duplicates:** Send two requests with the same event ID simultaneously to two replicas; unique constraint allows only one processing registration.
3. **Timeout after commit:** Consumer persists event while response drops; retry does not create a second incident or ticket.
4. **Out-of-order events:** Send resolved version 11 before firing version 10; final state is not rolled back.
5. **Valid late events:** Newer-version event arrives after retry delay; state updates if transition remains valid.
6. **Version gap:** Receive version 13 after version 10; system buffers or reconciles per policy.
7. **Post-retention replay:** Resend old event after inbox record expires; business key blocks duplicate side effects.
8. **Conflicting payload ID:** Same event ID with different payload hash; system detects and flags for investigation.
9. **New schema version:** Payload adds fields or changes schema; consumer handles compatibly or rejects cleanly.
10. **Bad signature or stale timestamp:** Request is rejected with zero side effects.
11. **DLQ replay:** After bug fix, event replays safely with an audit trail.
12. **Resolved vs. new firing generation:** Stale resolved event does not close a new generation of the same fingerprint.

Assert HTTP responses, inbox state, business state, outbox rows, actual notifications, and observability metrics. Seeing HTTP 2xx alone does not prove side effects happened exactly once.

## 19. Investigation Workflow for Duplicate or Out-of-Order Webhooks

When duplicate incidents/tickets or corrupted states appear:

1. Gather event ID, aggregate ID, sequence/version, and delivery attempts from logs.
2. Compare `occurred_at`, `sent_at`, and `received_at` to determine whether events arrived late or the sender retried.
3. Inspect inbox unique keys and processing status.
4. Verify whether the consumer committed before returning 2xx.
5. Inspect worker concurrency, queue partitioning, and transaction boundaries.
6. Compare current state against the last applied version.
7. Inspect DLQ, replay jobs, and dedup record retention.
8. Cross-check source state via the provider API if available.
9. Reconcile bad data, close duplicate incidents/tickets per procedure, and keep an audit trail.
10. Add a regression test reproducing the exact failure mode before shipping the fix.

Never delete event logs or inbox rows to "clean up" data before finding root cause. They may be the only evidence showing retries, ordering, and side effects that occurred.

## 20. Common Mistakes

- **Assuming every webhook arrives once:** Timeout retries cause duplicate side effects.
- **Deduplicating by payload hash:** Payloads contain volatile fields, or two valid events can look identical.
- **Storing event IDs only in memory:** Restarts or multiple replicas break protection.
- **ACKing before durable writes:** Senders stop retrying while the receiver lost the event.
- **Returning errors for already-processed duplicates:** Sparks retry storms with zero benefit.
- **Using receipt time for ordering:** Retried old events can arrive after newer events.
- **Omitting versions/generations:** Old resolved events overwrite new firing states.
- **Treating queue partitions as absolute ordering:** Partitions preserve enqueue order, not broken source ordering.
- **Infinite retries:** Poison events or bad schemas starve resources; enforce caps and DLQs.
- **Replaying after dedup expiration:** Re-triggers irreversible side effects.
- **Equating HTTP 2xx with exactly-once:** Success responses confirm acceptance per contract, not once-only downstream execution.
- **Putting event IDs into metric labels:** Causes high cardinality; use logs/traces for granular IDs.

## 21. Pre-Release Checklist for Webhook Consumers

For each webhook integration, verify:

- Which event IDs, delivery IDs, retry policies, and ordering rules does the provider offer?
- Is the idempotency key stable across retries and able to separate generations?
- Does the inbox have a durable unique constraint handling concurrent duplicates?
- Does the receiver return 2xx only after durable persistence per contract?
- Do side effects have independent idempotency or outbox/dedup safeguards?
- Are event versions/sequences validated before updating state?
- Are late, stale, version-gap, and replay cases governed by clear policies?
- Are source, send, and receipt timestamps stored separately?
- Is dedup retention long enough for retry/replay windows?
- Are signatures, TLS, schemas, payload size limits, and replay protection verified?
- Does the DLQ have an owner, alerts, and a replay procedure?
- Have duplicate, timeout-after-commit, out-of-order, and resolved-generation tests run?
- Do delivery metrics and logs avoid high-cardinality labels and sensitive data?

Handling duplicate, late, and out-of-order webhooks requires consumers to treat delivery timing and count as unreliable. When events carry stable identities, inboxes persist durably, side effects are idempotent, and state transitions are guarded by versions/generations, systems can absorb retries and replays without creating duplicate incidents or regressing state. Thorough observability alongside network-fault and concurrency tests keeps the notification path reliable even when intermediaries behave imperfectly.
