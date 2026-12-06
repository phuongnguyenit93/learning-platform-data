# Controlling Replays, Deduplication, and Business Side Effects During Catch-Up

Replays and reprocessing are often required after outages, restores, consumer failures, schema changes, or interrupted batches. Yet re-running a message is never simply "trying again": the first attempt may have committed before its response dropped; an event may already have charged a card, sent an email, or booked a shipment; or a consumer may have processed an event and crashed right before saving its checkpoint. Uncontrolled replays can create **duplicate orders, double charges, duplicate shipments, or repeated notifications**, reverse state transitions, overwrite newer data, and cascade across customers and partners.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It equips responders to decide whether replay is truly needed, distinguish retries from replays and rebuilds, understand delivery semantics, design idempotency/deduplication, preserve ordering and versioning, scope catch-up runs, anticipate side effects, coordinate approvals, monitor progress, reconcile outcomes, communicate, and refine runbooks.

> **Principle:** Before replaying, answer **what the first attempt already did, which side effects occurred, which system of record holds the right state, and how the same business intent is uniquely identified**. Replay is safe only with a clear scope, proper idempotency/version guards, rate limits, stop conditions, audits, and post-run outcome verification.

Events, IDs, counts, SQL, and states here are training examples. No replay, retry, publish, update, or repair command is pre-authorized. Every action affecting data or external systems requires policy-based owner/approver sign-off, dry-runs, stop plans, audits, and post-run reconciliation.

## 1. Distinguishing Retry, Replay, Reprocess, and Rebuild

| Action | Meaning | Example | Primary Risk |
|---|---|---|---|
| **Retry** | Re-attempt the same failed or ambiguous operation | Client resends request after timeout | First attempt may have committed; creates duplicates |
| **Replay** | Re-emit a message/event/record previously in the stream | Move events from archive/DLQ back to consumer | Repeated side effects, out-of-order state |
| **Reprocess** | Re-run logic on a dataset with new or fixed code/config | Recompute projections after a transform bug | New logic may alter business semantics |
| **Backfill** | Populate historical data not previously processed | Fill a new field on legacy records | Overwriting newer updates, heavy DB load |
| **Rebuild** | Reconstruct projections/indexes/caches from system of record | Rebuild search index | Missing cutoffs or re-triggering side effects if consumers are poorly designed |
| **Compensation / reversal** | Execute a compensating business action for an already-occurred side effect | Refund a duplicate charge | Not a technical rollback; requires business decisions |

Retries target single requests; replays target streams/sets of events; reprocessing reruns logic; rebuilds recreate read models; compensation fixes real-world consequences. Never swap these terms loosely in incident logs because each demands different safety gates.

## 2. Delivery Semantics: Why Messages Execute More Than Once

### 2.1. At-Most-Once, At-Least-Once, and Effectively-Once

| Semantics | Guarantee | Trade-off |
|---|---|---|
| **At-most-once** | Delivered/applied at most once per mechanism | May drop messages if faults happen pre-processing |
| **At-least-once** | Redelivered until ACK condition succeeds | Duplicates possible; consumers must be idempotent |
| **Narrowly scoped exactly-once** | Protocol/transaction boundary guarantees single effect within defined scope | Does not automatically span DBs, brokers, payment providers, and emails |
| **Effectively-once business outcome** | Idempotency/deduplication makes repeated deliveries yield one business result | Relies on keys, retention, atomicity, ordering, and side-effect guards |

A broker may guarantee single processing within its own transaction boundary, yet that **never guarantees** a payment provider charges once or an email sends once. Define the exact boundary of every guarantee.

### 2.2. Committed Before ACK/Checkpoint Was Saved

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Database
    B->>C: Event E-101
    C->>D: Apply order update
    D-->>C: Commit success
    Note over C: Process crashes before ACK/checkpoint
    B->>C: Redeliver E-101
    C->>D: Apply again
```

If the first apply commits and the consumer crashes pre-ACK, the broker redelivers. Without dedupe/idempotency, the second pass duplicates work or corrupts state. ACKing before committing risks losing events on crash. The sequence of **business effect, durable record, and acknowledgment** must be designed explicitly.

### 2.3. Mapping Confirmation Points

For every pipeline, document when a message is considered received; when the business transaction opens; when the DB commits; when external side effects complete; when outbox/offset/checkpoint writes persist; when the broker receives ACK; and what happens if the process crashes between any two steps.

A dashboard showing `consumer lag = 0` never proves messages applied cleanly or weren't skipped. An empty DLQ never proves zero events were dropped.

## 3. Idempotency: Same Intent, Multiple Attempts, One Business Outcome

### 3.1. Definition and Example

An idempotent operation can repeat with the final state matching a single execution within defined scope. For business logic, **the same intent** must be recognized consistently across repeated requests or events.

Example: creating a payment intent with key `pay-intent-7f2` sent three times returns the same intent outcome rather than charging three times. That key must never be reused for a different intent.

### 3.2. Designing Idempotency Keys

A sound key defines identity (business intent); scope (tenant, client, operation, resource, or merchant); stability (unchanged across retries); uniqueness (never collides with another intent in scope); retention (longer than retry/replay/recovery windows); payload binding (catches same key with differing payloads); result storage (persists state/result to return reliably); and concurrency (two simultaneous calls with one key never trigger two effects).

Never use random timestamps or delivery-attempt IDs as business identity. An event's ID may differ from the external operation's idempotency key.

### 3.3. Binding Keys to Payload/Semantics

When the same idempotency key arrives with a different payload, reject/flag the conflict per contract instead of silently returning cached outputs or running the new payload. Store a canonical payload digest alongside operation type, scope, and outcome state—canonicalizing decimals, timezones, nulls, and field ordering consistently.

### 3.4. Retention of Dedupe Records

If dedupe records expire after 24 hours while archives allow replaying events 7 days later, replays will re-trigger side effects. Retention must span client retry windows; broker retention; DLQ retention; backup/PITR recovery windows; DR/replay horizons; external provider idempotency windows; and incident resolution/audit durations.

When infinite retention is infeasible, use a **business ledger / unique constraint** or source-of-truth verification before old replays.

## 4. Dedupe Ledgers and Transaction Boundaries

### 4.1. Persisting Processing History Durably

A dedupe ledger may track:

| Field | Purpose |
|---|---|
| `consumer_name` | Consumer scope |
| `event_id` | Event identity |
| `business_key` | Entity / business intent |
| `payload_digest` | Detects same ID with differing payloads |
| `status` | Received, applied, failed, quarantined |
| `result_reference` | Created result/transaction reference |
| `entity_version` | Version post-application |
| `first_seen_at` | First observed time |
| `last_attempt_at` | Most recent attempt |
| `attempt_count` | Delivery/processing attempt count |
| `source_partition_offset` | Source position |
| `trace_id` | Telemetry correlation |

This does not require one exact table schema; unique constraints, inbox tables, outboxes, event stores, or provider idempotency APIs serve similar roles.

### 4.2. Atomicity Between Dedupe and Business Updates

Recording a dedupe marker before business updates risks marking an event handled even if the process crashes pre-commit. Updating business state before saving the marker risks re-applying on crash. When inside one database, commit the **inbox/dedupe marker and business change atomically** in one transaction.

When side effects happen outside the DB (payments, emails, shipping), no single ACID transaction spans both. Use outbox/saga patterns, provider idempotency, pending/confirmed states, and reconciliation. Never claim "end-to-end exactly-once" when only one step is transactional.

### 4.3. Unique Constraints Are One Layer of Defense

Unique constraints on business keys prevent duplicate rows, yet verify identity correctness; whether multiple attempts are valid per intent; whether soft-deletes/history require partial unique indexes; whether retries return prior results or conflict errors; and whether external side effects already ran.

A constraint blocks a duplicate DB row—it never refunds a duplicate provider charge.

## 5. Ordering, Versions, and Stale Events

### 5.1. Why Valid Events Out of Order Still Corrupt Data

Suppose orders move `CREATED → PAID → SHIPPED → DELIVERED`. Replaying `PAID` after `SHIPPED` on a naive consumer reverts order state backward. Event IDs aren't duplicated, yet business state breaks.

### 5.2. Ordering Protection Mechanisms

- **Partition keys:** route one aggregate's events to one partition when ordering is required.
- **Sequences/versions:** monotonically increment entity versions.
- **Optimistic concurrency:** apply events only when current version matches expected version.
- **Monotonic state transitions:** reject backward transitions without valid compensating events.
- **Causal dependencies:** apply events only once prerequisites exist.
- **Quarantine:** park out-of-order events for later handling rather than dropping them.

Broker ordering never holds across topics, partitions, or external systems—enforce semantics in consumers.

### 5.3. Illustrative Version Guard

Suppose an entity sits at version 12; an event targets version 13 with `expected_previous_version=12`. If the entity already reached version 14, the older event must not overwrite it—mark it stale/duplicate or investigate per contract.

Never rely on raw timestamps as versions under clock skew. Never force version 13 over version 14 merely to drain a DLQ.

## 6. Classifying Replays by Scope and Purpose

| Replay Type | Goal | Control Gates |
|---|---|---|
| **Single-message retry** | Retry one transient failure | Check first attempt, idempotency, retry budget |
| **DLQ replay** | Recover quarantined/dead-lettered events | Classify errors, schemas, dependencies, ordering |
| **Time-window replay** | Replay events within an interval | Lock cutoffs, partitions, duplicate guards, event scope |
| **Full topic replay** | Rebuild consumer/sink from scratch | Side-effect-free or idempotent consumers; fresh checkpoints |
| **Historical reprocessing** | Run updated logic over old data | Versioned logic, dry-runs, output diffs |
| **Backfill** | Populate missing historical data | Version guards, concurrency caps, checkpoints |
| **Compensation batch** | Fix business impact of occurred effects | Business approval, allowlists, dedicated audits |

Wider replays carry larger blast radii. Replay only the required subset with explicit **event IDs, partitions/offsets, time windows, tenants, schema versions, and rationale**.

## 7. Pre-Replay Checks: What Happened on the First Attempt?

### 7.1. Investigating the First Attempt

Before re-injecting messages, gather event IDs, business keys, and idempotency keys; payload/schema versions and digests; partitions/offsets, sequences, and timestamps; consumer versions, code/config/feature flags; trace IDs, attempt counts, and error classes; DB transaction IDs, commit statuses, and row versions; dedupe/inbox/outbox markers; provider/partner references and side-effect states; and DLQ reasons, retry histories, and manual interventions.

Distinguish **failed pre-commit**, **committed yet ACK lost**, **partial commit**, **external side effect succeeded while local state missed**, and **event processed yet projection broke**.

### 7.2. First-Attempt Decision Table

| State | Replay Suitable? | Checks Required |
|---|---|---|
| Confirmed failed before any effect | Yes, once root cause fixed | Dependencies/code/schema and retry budget |
| DB committed, consumer ACK lost | Only if idempotency/dedupe guaranteed | Transaction/row version and inbox marker |
| External provider accepted, DB unknown | Do not replay charge directly | Provider reference/status and reconciliation |
| Partial side effects | Needs saga/compensation or resume from checkpoint | Step states, ordering, owner |
| Payload invalid / schema incompatible | Do not replay before fixing decoder/contract | Schema versions, mappings, consumer compatibility |
| Stale / out-of-order event | Quarantine / resequence per policy | Aggregate version and prerequisites |
| Unknown | Hold state and investigate | Which audit/telemetry/ledger is missing |

When unknown, **unknown does not mean failed**. Never flush an entire DLQ automatically just because consumers came back online.

## 8. Dry-Runs and Canaries Before Broad Catch-Up

### 8.1. What a Dry-Run Must Show

A proper dry-run reports eligible event/record counts; previously deduplicated duplicates; stale/out-of-order events; incompatible payloads/schemas; business-key conflicts; potential external side effects triggered; target tables/partitions/tenants modified; estimated writes, locks, I/O, queue load, and duration; quarantined items and reasons; and input-set hash/manifest ensuring live execution runs on the exact same input.

Dry-runs must execute the exact same eligibility/ordering/idempotency logic as live runs without firing side effects. A syntax-check `SELECT` is not a replay dry-run.

### 8.2. Canarying

After dry-run and approval:

1. Pick a small representative cohort with bounded impact;
2. Define exact tenants, partitions, or key ranges;
3. Run at low concurrency;
4. Watch dedupe hits, conflicts, duplicates, latency, DB load, and downstreams;
5. Compare results against expected outcomes;
6. Halt on any stop condition breach;
7. Expand only upon owner confirmation.

Never pick the highest-risk transactions as a canary "just to test." Use approved cohorts/data with rollback plans.

### 8.3. Rate Limiting and Backpressure

Replays compete with live traffic for CPU, I/O, locks, connection pools, WAL, broker partitions, and external API quotas. Enforce per-consumer and downstream concurrency caps; batch sizes and pause intervals; rate limits / token buckets; exponential backoff with jitter; circuit breakers; admission controls prioritizing live traffic; provider quotas/rate limits; and monitoring of queue age, DB waits, storage latency, and error budgets.

Never crank up concurrency just to drain lag faster if checkout or payments degrade.

## 9. Business Side Effects During Replays

### 9.1. Side-Effect Matrix

| Event / Operation | Repeatable Side Effect | Risk | Controls |
|---|---|---|---|
| `OrderCreated` | Create order, send email, reserve stock | Duplicate orders/reservations/notifications | Unique business keys, inbox, outbox, state checks |
| `PaymentRequested` | Capture/authorize funds | Double charge | Provider idempotency / reference reconciliation |
| `ShipmentRequested` | Create shipping label/order | Two shipments for one order | Shipment keys, provider status, compensation |
| `PasswordResetRequested` | Send email/SMS | Spam or stale links | Notification dedupe, expiry, suppression policies |
| `AccessGranted` | Grant permissions | Excessive access or restoring revoked rights | Policy versions, revocation checks, audits |
| `InventoryReserved` | Deduct available stock | Double reservation, negative stock | Reservation IDs, atomic constraints, ledgers |
| `InvoiceIssued` | Issue fiscal invoice | Duplicate invoice numbers, compliance errors | Fiscal sequences, approvals, reconciliation |
| `WebhookDelivered` | Notify partner | Partner executes action twice | Delivery IDs, partner idempotency, receipts |

### 9.2. Impact Extends Beyond the Database

Replays can send duplicate emails, wrong SMS alerts, double charges, duplicate shipments, re-granted revoked permissions, partner webhooks with external effects, overwritten search indexes, or skewed reports. A DB rollback cannot undo any of these.

### 9.3. Compensation Is Not Reverse Replay

- **Reversal:** undo a business transaction, e.g., void/refund per provider state.
- **Compensation:** create a new forward action offsetting a completed step, e.g., canceling a reservation.
- **Rollback:** revert DB transactions/schemas within supported bounds.
- **Replay:** re-execute events/logic.

Never trigger compensation without knowing whether the initial side effect actually ran—you could double-reverse or double-compensate. Require business owner and partner confirmation.

## 10. Sagas and Multi-Step Workflows

### 10.1. Per-Step State Tracking

An order flow may create an order, reserve inventory, authorize payment, book a shipment, and send notifications. Crashing after step 3 and replaying from step 1 risks duplicating orders or reservations. Maintain saga/process state storing saga/transaction ID; step ID and sequence; status (`pending`/`started`/`succeeded`/`failed`/`compensated`); per-step idempotency keys; external references; retry counts and next actions; compensation states; deadlines/expiries; and manual-intervention owners.

### 10.2. Resuming from Verified Checkpoints

Replays should resume from the first incomplete step **after verifying** prior steps completed or were compensated. Never assume checkpoints saved atomically with external calls. A payment provider might have authorized funds before the callback dropped—query/reconcile the provider before calling authorize again.

### 10.3. State Machines Must Not Move Backward

If an order is `SHIPPED`, replaying `PAYMENT_AUTHORIZED` must never blindly reset it to `PAID`. Consumers must validate transitions, versions, and prerequisites. Old events may still log as duplicate/late without overwriting current state.

## 11. PostgreSQL: Observing Replay and Dedupe State with Read-Only SQL

Examples read data in authorized environments with assumed schemas. Scope queries with indexes and limits; never use these to edit or delete rows.

### 11.1. Summarizing Inbox/Dedupe by Status

```sql
SELECT
    consumer_name,
    status,
    COUNT(*) AS event_count,
    MIN(first_seen_at) AS oldest_seen,
    MAX(last_attempt_at) AS latest_attempt
FROM consumer_inbox
WHERE first_seen_at >= :window_start
  AND first_seen_at < :window_end
GROUP BY consumer_name, status
ORDER BY consumer_name, status;
```

The inbox table is illustrative; pull equivalent stats from broker offsets or event stores if used. Never assume complete dedupe if retention already purged older markers.

### 11.2. Detecting Duplicate Event IDs in Loaded Sets

```sql
SELECT
    consumer_name,
    event_id,
    COUNT(*) AS copies
FROM replay_audit_snapshot
GROUP BY consumer_name, event_id
HAVING COUNT(*) > 1
ORDER BY copies DESC
LIMIT 100;
```

Multiple delivery attempts may be valid in audit logs; separate **delivery records** from **business effects**. Duplicate event IDs do not automatically prove duplicate payments/orders.

### 11.3. Finding Same Idempotency Key with Differing Payloads

```sql
SELECT
    tenant_id,
    idempotency_key,
    COUNT(DISTINCT payload_digest) AS digest_versions
FROM idempotency_snapshot
GROUP BY tenant_id, idempotency_key
HAVING COUNT(DISTINCT payload_digest) > 1
ORDER BY digest_versions DESC
LIMIT 100;
```

Payload digests require identical canonicalization. Multiple digests per key can signal conflicts, schema migrations, or changed hash rules—never blindly pick the newest digest.

### 11.4. Finding Stale Events Relative to Aggregate Versions

```sql
SELECT
    e.event_id,
    e.aggregate_id,
    e.expected_version,
    a.current_version
FROM replay_candidate_snapshot AS e
JOIN aggregate_snapshot AS a
  ON a.aggregate_id = e.aggregate_id
WHERE e.expected_version < a.current_version
ORDER BY e.aggregate_id
LIMIT 100;
```

This filters stale candidates under assumed versioning. Some historical events may still need applying to audit logs or projections without mutating current state—follow the consumer contract.

### 11.5. Checking Side Effects by Provider Reference

```sql
SELECT
    provider_reference,
    COUNT(*) AS local_effect_records,
    COUNT(DISTINCT business_intent_id) AS distinct_intents
FROM payment_effect_snapshot
GROUP BY provider_reference
HAVING COUNT(*) > 1
ORDER BY local_effect_records DESC
LIMIT 100;
```

Verify actual status directly with the provider under security/authorization procedures and business intents. Never trigger refunds/voids solely from SQL outputs.

## 12. Designing a Replay Runbook

### 12.1. Mandatory Metadata for a Replay Job

| Field | Purpose |
|---|---|
| `replay_job_id` | Unique ID for the run |
| `incident_id` | Linked incident |
| `source` | Topic/archive/DLQ/table/snapshot |
| `input_manifest` | Event IDs, partitions, offsets, or key ranges |
| `cutoff` | Time/offset/version boundary |
| `consumer_logic_version` | Code/schema/config version |
| `idempotency_policy` | Key scope, retention, and dedupe source |
| `ordering_policy` | Sequence/version/partition rules |
| `side_effect_policy` | Suppress, simulate, allow, or compensate |
| `rate_limit` | Concurrency/batch/backpressure caps |
| `approval_reference` | Approvers / decision ID |
| `stop_conditions` | Halt thresholds |
| `result_manifest` | Applied, duplicate, skipped, failed, quarantined counts |

### 12.2. Ten-Step Workflow

1. Declare replay goal and incident/business impact.
2. Lock system of record, input manifest, and cutoff.
3. Investigate first attempts and side effects.
4. Verify idempotency, dedupe retention, ordering, and versioning.
5. Classify eligible, stale, invalid, and unknown events.
6. Dry-run, forecasting load and side-effect lists.
7. Approve scope, rate limits, stop conditions, and owners.
8. Run small canary and verify outcomes.
9. Scale carefully, persisting checkpoints/audits and halting on triggers.
10. Reconcile business outcomes, downstreams, and unrun subsets; hand off / postmortem.

### 12.3. Stop Conditions

Stop or pause per runbook if duplicate business effects cross thresholds; idempotency conflicts spike or dedupe stores become unavailable; version/ordering conflicts climb; payload/schema incompatibilities appear; DB latency/locks/WAL/storage or live SLIs degrade; provider quotas/throttles or external side effects look unclear; input manifests shift between dry-run and run; audits/checkpoints fail to persist; or consumers start skipping events outside policy.

Stopping never means deleting inputs or resetting offsets—retain state and evidence for further investigation.

## 13. Reprocessing After Code or Schema Changes

### 13.1. Versioning Logic

When fixing transform bugs, track which events used old vs. new logic. Store `processor_version`, `schema_version`, `mapping_version`, or equivalents. Reprocessing historical events under new logic changes outputs—compare expected diffs beforehand.

### 13.2. Separating Side-Effect-Free from Side-Effecting Replays

- **Projection rebuilds:** write only to search/read models; usually rebuildable if sources are clean and idempotent.
- **Business commands:** trigger payments, shipments, entitlements, or emails; require side-effect guards and approvals.
- **Audit reconstruction:** rebuilds history without re-executing external actions.
- **Field backfills:** update internal data only, still needing version guards to avoid overwrites.

Simulation/no-side-effect modes help dry-runs, provided simulation exercises identical eligibility logic.

### 13.3. Schema Compatibility and Event Evolution

Legacy consumers may fail on new fields/enums. Before replaying historical events, check schema registry/compatibility; supply defaults/mappings for missing fields; preserve enum and unit semantics; never equate null with zero unless valid; handle unknown enums per policy; verify ordering across transformed events; and log the logic version used.

Never reprocess full history just because new code deployed—require clear scope and justification.

## 14. Verifying Business Impact Post-Replay

### 14.1. Metrics Must Go Beyond Throughput

Track eligible, attempted, applied, duplicate, skipped, failed, and quarantined events; unique business intents/effects; idempotency conflicts; aggregate version/transition violations; payment captures/refunds/authorizations; order/shipment/reservation counts and states; external provider responses/references; DB latency, locks, WAL, storage, CPU, and pools; queue age, partition lag, DLQs, and freshness; plus user-facing SLIs and support tickets.

Rising processed event counts never prove business accuracy. Shrinking lag paired with rising duplicates is a failed replay.

### 14.2. Before/After Reconciliation

Capture a pre-replay baseline at a consistency point: unique business keys; confirmed effects and states; version/sequence watermarks; business invariants; side-effect references; and DLQ/unknown sets.

Post-replay, re-measure the exact scope, separating expected from unexpected changes and confirming untouched records outside the manifest remained unchanged.

### 14.3. Handling Duplicates That Occurred

1. Stop the replay source generating more duplicates.
2. Preserve event, transaction, and provider references.
3. Separate duplicate records, duplicate events, and duplicate external effects.
4. Identify the canonical business intent and real external status.
5. Business owner selects no-op, reversal, refund, cancellation, merge, or manual review.
6. Execute compensation with approval and audits.
7. Re-reconcile ledgers, customer states, and downstreams.
8. Update dedupe/idempotency designs and the incident timeline.

Never delete duplicate rows just to "fix COUNTs"—you destroy audit trails and leave external side effects intact.

## 15. Incident Command, Roles, and Decision Authority

### 15.1. Role Assignment

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Severity, priorities, replay scope, resources, stop/escalation gates, comms cadence |
| **Replay / Consumer Lead** | Input manifests, code/schema versions, offsets, ordering, execution, checkpoints |
| **Database / Data Owner** | System of record, transaction states, dedupe ledgers, data repairs, invariants |
| **Application / Domain Owner** | Business identities, idempotency, state transitions, customer impact |
| **Integration / Partner Owner** | Payments, shipments, webhooks, email/SMS, external reconciliation |
| **SRE / Platform** | Capacity, rate limits, queues/brokers, observability, pause/rollback controls |
| **Security / Privacy** | PII, authorization, audits, disclosures, abuse controls |
| **Comms / Scribe** | Decision log, knowns/unknowns, stakeholder updates, handoffs |

### 15.2. Decisions Requiring Explicit Approval

- Replay scope and cutoffs;
- Allowing external side effects vs. projection-only rebuilds;
- Altering idempotency/dedupe policies;
- Compensations, refunds, cancellations, or merges;
- Running replays on production vs. isolated targets;
- Rate limits exceeding normal service budgets;
- Purging DLQs/archives or shortening retention;
- Resuming consumers after a halt;
- Closing incidents while unknowns remain.

Command execution access never grants financial or data-impact authority. Log proposers, approvers, operators, verifiers, and evidence.

### 15.3. Bridge Cadence

Update per batch/canary or set cadence: input manifest and processed count; applied/duplicate/skipped/failed/quarantined counts; side effects and business impact; live SLIs/capacity; margin to stop conditions; and next decision plus owner.

## 16. Communicating During Catch-Up Replays

### 16.1. Substantiated Phrasing

| Avoid Saying | Say Instead |
|---|---|
| "Replay done, queue is clean" | "Input manifest processed; verifying business effects and quarantined events" |
| "Exactly-once so duplicates are impossible" | "Consumer enforces DB-scoped idempotency; reconciling external provider effects" |
| "Events failed so retry everything" | "Classifying first-attempt states and selecting eligible replay set" |
| "Duplicates deleted" | "Duplicate effects classified; business owner approving compensation plan" |
| "Lag dropped so recovery is done" | "Lag dropped; verifying ordering, completeness, uniqueness, and user outcomes" |
| "No duplicates because unique constraint" | "DB constraint blocks one row-duplicate class; checking providers and other side effects" |

### 16.2. Internal Update Template

> **11:40 ICT — INC-REPLAY-EXAMPLE — Canary Running**
>
> **Scope:** 4,200 events in manifest across approved partitions and cutoff; consumer logic v3.
>
> **Current results:** 3,900 applied, 250 deduplicated, 30 stale quarantined, 20 schema errors unhandled. These are event counts, not final business outcomes.
>
> **Side effects:** Payment owner verifying 4 intents with unclear provider status; notifications suppressed per policy.
>
> **Load:** DB latency within bounds, queue age falling; holding concurrency flat.
>
> **Next decision:** Hold canary, reconcile the 4 payment intents, and fix schema mapping for the 20 events before requesting the next batch.

### 16.3. User Notifications

Communicate only verified impacts: which transactions are processing, whether users need to act or avoid retrying, approved refund/cancellation status, and next update time. Never say "processed" merely because messages finished draining.

## 17. Replay Record Template and Pseudocode

### 17.1. Illustrative YAML

Learning sample—not a production config:

```yaml
replay_job_id: REPLAY-INC-EXAMPLE-001
incident_id: INC-REPLAY-EXAMPLE
state: canary

source:
  type: dead_letter_queue
  topic: orders-events
  input_manifest: "manifest-sha256-reference"
  partition_scope: [2, 3]
  offset_start: 120000
  offset_end: 124200
  cutoff: "11:00 ICT"

processor:
  consumer_name: order-projection
  code_version: v3
  schema_version: v5
  mapping_version: v2

safety:
  idempotency_key_scope: tenant_operation_business_intent
  dedupe_retention: "Longer than replay and recovery horizon"
  ordering: aggregate_version
  version_guard: enabled
  external_side_effects: suppressed_for_canary
  dry_run_reference: "evidence-id"
  approved_allowlist: "approval-reference"

execution:
  batch_size: 100
  max_concurrency: 2
  rate_limit: "Approved per-service budget"
  stop_conditions: [duplicate_threshold, live_slo_breach, version_conflict]
  checkpoint_durable: true

results:
  attempted: 4200
  applied: 3900
  deduplicated: 250
  quarantined: 50
  business_outcomes_reconciled: pending

approval:
  incident_commander: ic-oncall
  domain_owner: orders-owner
  partner_owner: payments-owner
  approval_reference: "decision-id"
```

Figures are illustrative. Real records require immutable manifests, timezone-aware timestamps, exact offset semantics, and traceable approvals.

### 17.2. Replay Gate Pseudocode

```text
scope = freeze_input_manifest(source, cutoff, partitions, ids)
first_attempts = inspect_commit_dedupe_and_external_effects(scope)

eligible = classify(
    confirmed_failed,
    already_applied,
    uncertain,
    stale_or_out_of_order,
    invalid_payload,
    unknown
)

verify_idempotency_scope_retention_and_version_guards(eligible)
dry_run = simulate_business_effects_without_side_effects(eligible)
obtain_domain_and_incident_approval(dry_run)

run_small_canary_with_rate_limit(eligible)
if duplicate_or_live_slo_or_integrity_stop_condition:
    pause_without_discarding_offsets_or_evidence()
else:
    expand_in_controlled_batches()

reconcile_business_outcomes_and_external_providers()
record_applied_duplicate_skipped_failed_quarantined_and_unknown()
```

This pseudocode emits no messages, calls no providers, and never replaces approved replay tooling.

## 18. Recovery Gates and Postmortems

### 18.1. Post-Replay Verification Gates

| Gate | Evidence | Insufficient |
|---|---|---|
| **G1 — Scope** | Locked input manifest, cutoff, partitions, and consumer version | "Replay all" without manifest |
| **G2 — First attempt** | Commit/ACK/provider/dedupe states classified | Client error logs alone |
| **G3 — Idempotency** | Key scope, retention, payload binding, atomicity, concurrency verified | Unique constraint alone |
| **G4 — Ordering / version** | Aggregate versions, sequences, and state transitions valid | Broker lag dropped |
| **G5 — Side effects** | Payment/order/shipment/email/provider effects verified | Consumer logged success |
| **G6 — Execution safety** | Dry-run/canary/rate limits/checkpoints/stop gates active | Job exited code 0 |
| **G7 — Reconciliation** | Unique business outcomes and invariants pass; duplicates handled | Event count equals input count |
| **G8 — User outcomes** | Users see accurate state without duplicate charges/shipments/emails | Empty queue |
| **G9 — Audit / handoff** | Applied/deduped/skipped/quarantined/unknown have counts and owners | DLQ purged |

### 18.2. Postmortem Questions

- Why were events redelivered without dedupe/idempotency?
- Were ACKs/checkpoints persisted relative to business commits with right semantics?
- Was dedupe retention shorter than replay/recovery horizons?
- Were business identities and idempotency key scopes well-defined?
- Did external side effects support provider idempotency/reconciliation?
- Did ordering/version guards protect aggregate transitions?
- Were replay manifests, cutoffs, and input sets reproducible?
- Did dry-runs accurately simulate eligibility and side effects?
- Did rate limits/backpressure shield live traffic?
- Did DLQs/quarantines track reasons, owners, and retry policies?
- Were duplicates handled via business compensation rather than deleting rows?
- Did dashboards separate message throughput from business outcomes?

Improvements need owners/deadlines/acceptance criteria: inbox/outbox patterns, idempotency registries, dedupe retention policies, event schema compatibility, replay simulators, side-effect suppression modes, provider reconciliation, version guards, replay rate limits, DLQ ownership, and tabletops.

## 19. Checklist for Controlling Replays and Business Impact

- [ ] Distinguished retry, replay, reprocess, backfill, rebuild, and compensation.
- [ ] Identified delivery semantics and exact boundaries of "exactly-once" claims.
- [ ] Gathered first-attempt states, commits/ACKs/checkpoints, transaction IDs, and provider references.
- [ ] Locked system of record, business identities, input manifests, cutoffs, partitions, and consumer versions.
- [ ] Classified confirmed failed, already applied, uncertain, stale, invalid, and unknown.
- [ ] Verified idempotency key scopes, payload bindings, uniqueness, retention, and concurrency guards.
- [ ] Verified atomicity or reconciliation between dedupe/inbox and business effects.
- [ ] Verified ordering, aggregate versions, state transitions, and prerequisites.
- [ ] Defined explicit suppress/allow/compensate policies for external side effects.
- [ ] Dry-run quantified expected applied/duplicate/stale/invalid counts, side effects, and load.
- [ ] Approved small canary, rate limits, backpressure, checkpoints, and stop conditions.
- [ ] Never replayed entire DLQs or topics merely because consumers came online.
- [ ] Monitored live SLIs, DB/storage/locks, queue age, provider quotas, and duplicates.
- [ ] Pauses preserve evidence/offsets/checkpoints; never purged DLQs just to clean dashboards.
- [ ] Reconciled business outcomes, payments, shipments, inventory, notifications, and permissions.
- [ ] Handled any occurring duplicates via business owners rather than deleting rows.
- [ ] Re-ran invariants and verified out-of-scope records stayed untouched.
- [ ] Communications separate message counts from business outcomes.
- [ ] Recorded counts and owners for applied, deduped, skipped, failed, quarantined, and unknown.
- [ ] Postmortem drives improvements in idempotency, ordering, retention, replay tooling, and drills.

**Remember:** Safe replay never starts with clicking "run again." It starts with knowing **what happened the first time, which key identifies the business intent, which side effects already ran, and whether ordering/versions remain valid**. Bound inputs, dry-run, canary, throttle, enforce stop gates, reconcile at the business level, and conclude only when **zero out-of-contract duplicates remain, transactions are accurate, and users suffer no repeated side effects**.
