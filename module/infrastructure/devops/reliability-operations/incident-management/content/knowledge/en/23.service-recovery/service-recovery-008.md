# Safely Handling Replays, Retries, and Interrupted Tasks

## Learning Objectives

After this lesson, learners can:

- Distinguish **replay**, **retry**, **redrive**, **resume**, and **compensation**; choose the right action based on task state and already-applied side effects.
- Explain at-most-once, at-least-once, and the limits of exactly-once delivery semantics; design logical-operation handlers that absorb duplicate deliveries without duplicating business effects.
- Build a **replay manifest** with fixed scope, snapshots, exclusion lists, dry-runs, rate caps, approvals, and audits; avoid bulk replays driven by live dynamic queries.
- Resume interrupted tasks using checkpoints, leases, fencing tokens, and durable state verification; prevent stale workers from writing after losing ownership.
- Classify retryable, permanent, and unknown errors, applying retry budgets, backoff, jitter, deadlines, and circuit breakers to prevent retry storms.
- Handle timeouts after side effects using idempotency keys, operation ledgers, and reconciliation; distinguish "no response" from "not executed."
- Protect ordering, schema compatibility, DLQs, poison messages, Sagas, and compensations during redrives.
- Coordinate replays/retries in **Incident Command**, log evidence, verify results, and improve runbooks/postmortems for **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Why Can Replays and Retries Worsen an Incident?

A payment service sends a capture request to its provider. The worker succeeds at the provider, yet times out before ACKing the broker. The message redelivers. If the worker generates a fresh idempotency key on the second try, the provider may charge the customer twice.

Another scenario: an export job processes 10,000 records before its worker crashes at record 7,500. Restarting from the beginning without checkpoints/idempotency re-sends or duplicates the first 7,500 records. Resuming blindly from 7,501 when record 7,500's checkpoint never committed durably risks skipping or corrupting data.

Common recovery operations:

- **Replay:** re-emitting a set of historical events/messages or re-executing prior logical operations.
- **Retry:** re-attempting a failed or uncertain operation after classifying the error.
- **Redrive:** moving messages from a DLQ/quarantine back into processing after fixing root causes and getting approval.
- **Resume:** continuing a long-running task from a verified, durably committed checkpoint.
- **Compensation:** executing a business-level offsetting action to undo or balance an existing side effect—not a reverse replay.

Each action can mutate databases, payment providers, inventory, emails, webhooks, or access rights. Therefore, **messages may be delivered multiple times; business side effects must be governed by operation identity, idempotency, and reconciliation**.

In the **Service Recovery** chapter, the goal is not emptying queues or turning job indicators green. The goal is driving every logical operation to a verifiable business outcome without omissions, duplications, ordering bugs, or system overload.

> **Principle:** Before retrying or replaying, answer three questions: which operation is being processed, which side effects may already have occurred, and what evidence makes retrying safe?

### 1.1. Replay Is Not Synonymous with Retry

| Action | Starting Point | Goal | Key Checks |
| --- | --- | --- | --- |
| **Retry** | Failed / transient-error / unknown operation | Bounded re-attempt | Error class, idempotency, deadline, retry budget |
| **Replay** | Historical set of events or operations | Scoped reprocessing | Manifest, ordering, duplicates, schema, side effects |
| **Redrive** | Messages sitting in DLQ/quarantine | Return fixed items to main flow | Poison root cause, owner, batching, audit |
| **Resume** | Long task with checkpoint | Continue from durable progress | Checkpoint, lease, fencing, input snapshot |
| **Compensation** | Committed side effect needing offset | Move business state to approved resolution | Business authorization, saga state, idempotency |

For example, webhook timeouts need **reconciliation then retry**. A corrupted projection from a consumer bug needs **event replay** into a fresh projection. A stalled large export needs **resume from checkpoint**. A captured payment on a canceled order needs a **refund/compensation**, not replaying the capture.

### 1.2. Patterns of "False Success"

- Broker ACK succeeded while the database transaction never committed.
- Worker handler returned HTTP 200 before downstream confirmed the side effect.
- Job vanished from the active queue because it moved to the DLQ.
- A retry attempt returned success while the logical operation stayed UNKNOWN.
- Checkpoint advanced before output committed durably.
- Replay finished, yet ran against the wrong tenant, version, or order.
- Dashboards counted raw attempts instead of logical operations.

Never rely on one technical status as a substitute for business outcome. Every operation class must define its **commit point**, final state, and authoritative reconciliation source.

## 2. Delivery Semantics and the Limits of Exactly-Once

### 2.1. At-Most-Once

Messages execute at most once under system semantics. If a consumer crashes after ACKing but before committing side effects, the operation is lost. This avoids duplicate deliveries at the cost of potential job loss.

Suitable for droppable telemetry or best-effort signals; unsuitable by default for payments, inventory, entitlements, or guaranteed workflows.

### 2.2. At-Least-Once

Messages redeliver until ACKed or moved per retry/DLQ policy. This prevents message loss, meaning one logical operation may arrive multiple times.

Consumers must:
- Use stable logical operation IDs.
- Scope idempotency keys per side effect.
- Persist durable processing states.
- Handle timeouts and duplicate deliveries.
- Reconcile whenever downstream commit status is uncertain.

This is the standard semantics of most queues and event streams. **At-least-once delivery does not guarantee exactly-once business effects.**

### 2.3. Exactly-Once: Always Specify Scope

"Exactly once" may mean only:
- Once within a single broker transaction.
- Once when writing to a single transactional/idempotent DB.
- Once per consumer group updating a projection.
- Once across databases, payment providers, emails, and webhooks combined.

That final cross-system scope cannot be guaranteed by a broker alone. If the DB commits and the response drops, the consumer cannot tell. If a provider lacks idempotency or lookup by operation reference, applications require reconciliation or manual review.

More accurately, target **effectively-once within defined scope**: deliveries may repeat, yet operation ledgers, idempotency keys, transaction boundaries, and reconciliation prevent duplicate side effects under tested conditions.

### 2.4. Distinguishing Identities

| Identity | Purpose | Should It Change on Retry? |
| --- | --- | --- |
| Event ID | Identifies original event | No |
| Logical operation ID | Identifies business intent | No |
| Idempotency key | Deduplicates one side effect in scope | No, for the same operation/effect |
| Attempt ID | Identifies one execution attempt | Yes, unique per attempt |
| Replay run ID | Identifies one replay execution batch | Yes, unique per batch |
| Correlation / causation ID | Links events and actions | Retain link to original operation |
| Compensation operation ID | Identifies offsetting action | Generated separately, linked to original |

Never use Attempt ID as an idempotency key; doing so turns every retry into a brand-new operation downstream.

## 3. Operation and Attempt State Model

### 3.1. Reference State Machine

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CLAIMED
    CLAIMED --> RUNNING
    RUNNING --> SUCCEEDED: durable outcome verified
    RUNNING --> RETRY_WAIT: retryable failure
    RUNNING --> UNKNOWN: side effect uncertain
    RUNNING --> CHECKPOINTED: durable checkpoint
    CHECKPOINTED --> CLAIMED: safe resume with new fence
    RETRY_WAIT --> CLAIMED: retry due and budget available
    UNKNOWN --> SUCCEEDED: reconciliation confirms effect
    UNKNOWN --> RETRY_WAIT: reconciliation confirms no effect
    UNKNOWN --> MANUAL_REVIEW: cannot determine safely
    RUNNING --> DLQ: permanent/poison after policy
    DLQ --> CLAIMED: approved redrive
    RUNNING --> CANCELLED: valid cancellation
    MANUAL_REVIEW --> SUCCEEDED: verified final outcome
    MANUAL_REVIEW --> COMPENSATION_PENDING: approved compensation
    COMPENSATION_PENDING --> COMPENSATED
```

This is a conceptual state model. Actual systems may use different names, provided states stay consistent and transitions are audited.

### 3.2. Operation State Differs from Attempt State

One logical operation can span multiple attempts:
- Operation `op-123` stays RUNNING/UNKNOWN.
- Attempt `a-1` ends in TIMEOUT.
- Attempt `a-2` starts running.
- Replay run `replay-2026-04` selects that operation.
- Provider side effects may already have succeeded during `a-1`.

Never mark an operation FAILED simply because one attempt timed out. Equally, never mark an operation SUCCEEDED just because one attempt returned 200 without verifying durable outcome.

### 3.3. Invariants to Preserve

1. Each logical operation keeps one stable ID across retries and replays.
2. Each side effect within scope keeps a stable idempotency key.
3. New attempts never erase prior attempt history.
4. UNKNOWN never automatically turns into FAILED merely on timeout.
5. Checkpoints advance only after corresponding steps commit or support idempotent recovery.
6. Workers losing leases cannot commit results after a newer worker takes over.
7. Compensations are distinct operations with authorization and causation links.
8. Operations reach final states only when evidence satisfies contract rules.

## 4. Building a Fixed-Scope Replay Manifest

### 4.1. Never Replay from Unsnapshotted Dynamic Queries

Running "grab all failed events from the last 30 days and replay" can:
- Re-select events already fixed and succeeded.
- Miss events arriving after query execution.
- Pull in unintended tenants or operation types.
- Feed incompatible event schemas.
- Re-execute committed side effects.
- Shift targets across repeated runs.

Before replaying, generate an **immutable manifest** pinning the exact operation set.

### 4.2. What Belongs in a Manifest?

| Field | Purpose |
| --- | --- |
| Replay run ID | Identifies the replay run |
| Service / environment | Scopes target service and env |
| Source / topic / table | Origin of events/operations |
| Selection criteria | Timeframe, event type, schema, tenant tier, partition |
| Snapshot / watermark | Freezes dataset at creation time |
| Operation / event IDs | Exact list of selected IDs |
| Input checksum / count | Detects manifest tampering or drift |
| Included / excluded counts | Explains why items were kept or skipped |
| Eligibility status | SAFE_TO_REPLAY, ALREADY_DONE, UNKNOWN, BLOCKED |
| Idempotency scope | Key structure and target side effect |
| Ordering contract | Partition/aggregate sequence requirements |
| Rate / concurrency limits | Load caps |
| Approver / owner | Who approved and who executes |
| Dry-run evidence | Pre-run counts and warnings |
| Start / end and audit | Actual execution timeline and results |

Store manifests in an approved audit/run ledger. Omit sensitive payloads when operation IDs and secure references suffice.

### 4.3. Pre-Run Classification

Assign every operation one status:

- **ALREADY_DONE:** final effect verified; skip replay.
- **SAFE_TO_REPLAY:** zero side effects yet, or idempotent side effects verified.
- **UNKNOWN:** side-effect state unclear; reconcile first.
- **BLOCKED:** schema, authorization, dependency, or business condition unmet.
- **EXPIRED / CANCELLED:** excluded only when policy and audits permit.
- **DUPLICATE_SOURCE:** multiple events represent one logical operation; dedupe per contract.
- **MANUAL_REVIEW:** high risk/value; cannot auto-decide.

Never lump UNKNOWN into SAFE_TO_REPLAY. That is one of the most frequent causes of double charges, duplicate shipments, and repeated notifications.

### 4.4. Dry-Run and Approval

Dry-runs trigger zero side effects. They must:
1. Count operation IDs and check uniqueness.
2. Cross-check operation ledgers and downstream references.
3. Verify schema/version/consumer compatibility.
4. Identify ordering/partition constraints.
5. Estimate work/capacity and downstream calls.
6. Separate ALREADY_DONE, SAFE, UNKNOWN, BLOCKED, and EXPIRED.
7. Inspect sample payloads and audit access.
8. Generate a manifest checksum and obtain policy-compliant approval.

A dry-run showing "0 errors" does not prove safety if the operation ledger lacks coverage or downstream side effects cannot be queried.

### 4.5. Preserve Original Identities and Timestamps

During replay:
- Keep original event IDs and logical operation IDs.
- Generate new attempt IDs and replay run IDs.
- Preserve `event_created_at`, `original_attempt_at`, and `replayed_at`.
- Never overwrite original business timestamps with replay time.
- Preserve tenant, aggregate key, causation, and correlation IDs.
- Never mutate historical payloads just to fit new consumers; use audited migration/version adapters.

This keeps **when the event occurred** cleanly separated from **when recovery reprocessed it**.

## 5. Resuming Interrupted Tasks via Checkpoints and Leases

### 5.1. Long-Running Tasks Need Durable Checkpoints

Examples: 1-million-row exports, batch reconciliations, migrations, media processing, or projection replays. After interruption, establish:
- Which input snapshot was running?
- Which cursor/sequence committed last?
- Is the last step's output durable?
- Were external side effects emitted?
- Can an old worker still write?
- Can we resume under current code/schema versions?

Checkpoints typically record:
- Job ID and run ID.
- Input snapshot/version/watermark.
- Cursor/offset/partition and last committed sequence.
- Output reference/checksum.
- Completed stage and pending stage.
- Worker lease / fencing token.
- Code/schema version.
- Checkpoint timestamp and audit.

### 5.2. Never Advance Checkpoints Before Output Is Durable

Two classic ordering bugs:

**Bug A – Checkpoint before side effect**

1. Persist cursor = 500.
2. Worker crashes before writing record 500 output.
3. Resume starts at 501.
4. Record 500 is silently lost.

**Bug B – Non-idempotent side effect before checkpoint**

1. Send webhook for record 500.
2. Partner receives webhook.
3. Worker crashes before updating checkpoint.
4. Resume restarts at 500.
5. Webhook sends twice.

Remedies:
- Commit output and checkpoint in the same transaction when sharing a DB/transaction boundary.
- Use a transactional outbox for post-commit side effects.
- Supply stable idempotency keys on downstream calls.
- Maintain per-item operation ledgers for multi-effect jobs.
- Where atomicity is impossible, mark UNKNOWN and reconcile before resuming.

### 5.3. Chunk Checkpoints and Progress Watermarks

For batch jobs:
- Split into chunks bounded by size and runtime.
- Record chunk start/end, input version, and checksums.
- Advance watermarks only once every side effect in the chunk has a durable outcome.
- Track failures/unknowns separately; never mark a chunk complete with unresolved items.
- Retry chunks only when all items are idempotent; otherwise reconcile item by item.

Watermarks must reflect **commit points**, not the last item read by a worker.

### 5.4. Leases and Fencing Tokens Block Stale Workers

An older worker can pause during a network partition or long GC, lose its lease, then wake up and resume writing just as a new worker claims the job. Without fencing, both write concurrently.

Reference defense:
- Time-bounded leases with heartbeats.
- Every claim issues a **monotonically increasing fencing token**.
- Every state write/checkpoint validates the current token.
- Writes carrying older tokens are rejected.
- New workers resume only after checking durable checkpoints and operation ledgers.

Lease timeouts alone are insufficient because paused workers do not know they lost their lease. Fencing tokens must be enforced at the storage write boundary.

### 5.5. Resuming Differs from Restarting

| Situation | Action |
| --- | --- |
| Durable checkpoint, verified output | Resume from next checkpoint |
| Checkpoint trails committed output | Reconcile ledger/output, then advance checkpoint |
| Checkpoint leads actual output | Stop, investigate invariant; never skip the gap |
| Old worker still holds valid lease/fence | Block concurrent writes from new worker |
| Schema/input snapshot changed | Re-plan or launch new run with migration |
| UNKNOWN side effects present | Reconcile before resuming |
| Corrupted checkpoint / checksum mismatch | Quarantine; restore from durable backup per policy |

Never "just restart the container" when tasks hold side effects or unclear checkpoint semantics.

## 6. Idempotency and Deduplication for Safe Replays

### 6.1. Idempotency Keys Must Represent One Intent

Examples:
- `capture:order-123:payment-1`
- `send-webhook:partner-A:event-987`
- `reserve-stock:warehouse-2:order-123:line-4`

Retries of the same side effect must reuse the exact key. Never embed:
- Attempt timestamps.
- Fresh random UUIDs per retry.
- Worker IDs.
- Replay run IDs in place of operation IDs.

If one event triggers multiple distinct valid side effects, keys must distinguish effect and scope—never share one key across unrelated actions.

### 6.2. Operation Ledger

A minimal ledger tracks:

| Field | Meaning |
| --- | --- |
| `logical_operation_id` | Stable business ID |
| `effect_name / scope` | Controlled side effect |
| `idempotency_key` | Key sent downstream |
| `status` | PENDING/RUNNING/SUCCEEDED/UNKNOWN/FAILED_FINAL |
| `attempt_count` | Execution count |
| `downstream_reference` | Provider/DB reference |
| `response_hash / status` | Result evidence without necessarily storing sensitive payloads |
| `last_attempt_at` | Timeline tracking |
| `replay_run_id` | Associated replay run |
| `fencing_token` | Current write authority |

Ledgers require unique constraints on keys within scope and transactional persistence. Putting an idempotency field in code without durable uniqueness constraints is insufficient.

### 6.3. Idempotency Retention Must Outlast Replay Windows

If a provider retains keys for 24 hours while DLQ redrives occur 7 days later, reusing the same key looks brand-new to the provider. Track:
- Provider key retention and uniqueness scope.
- Max retry/replay window.
- DLQ retention and manual replay window.
- Local ledger retention.
- Event archive/backfill policies.

Once downstream keys expire, **never assume retries are safe**. Use provider references, ledger reconciliation, or manual review.

### 6.4. Deduplication Does Not Replace Business State Checks

A key might read SUCCEEDED in the ledger while later business actions canceled or compensated the order. Always inspect current business and saga state prior to replay. Dedupe records block repeating old effects; they do not confirm whether the operation remains valid.

## 7. Handling Timeouts and Uncertain Side Effects

### 7.1. Timeout Does Not Equal Failure

A timed-out request could have:
1. Never left the client.
2. Reached the gateway without reaching the provider.
3. Reached the provider without committing.
4. Committed at the provider while the response dropped.
5. Returned a response right as the client crashed before updating the ledger.

From a timeout alone, a worker cannot distinguish these five states.

### 7.2. UNKNOWN → Reconcile Workflow

1. Log operation ID, idempotency key, attempt ID, timestamp, and downstream reference.
2. Set operation to UNKNOWN; never generate a new key.
3. Query provider/ledger via reference/idempotency key using authorized APIs.
4. If committed: record final success and update local state transactionally.
5. If downstream confirms never executed: retry with the same key per contract.
6. If indeterminable: keep UNKNOWN and escalate to manual review per policy.
7. Save reconciliation evidence and timestamps.

If the provider lacks query APIs, use settlement reports, callbacks, or formal reconciliation contracts—never guess from HTTP timeouts.

### 7.3. Late Responses After Retries Have Started

An older attempt may respond after a retry already launched. Systems must:
- Tie responses to both attempt ID and operation ID.
- Allow only one valid final state per state machine rules.
- Use compare-and-set/versioning so stale responses cannot overwrite newer state.
- Reconcile side effects if two downstream calls could have committed.
- Never drop late responses blindly just because the active attempt moved on.

## 8. Retry Policies: Classification, Budgets, and Backoff

### 8.1. Retry Only Recoverable Errors

| Error Class | Example | Action |
| --- | --- | --- |
| Transient network | Connection reset, DNS timeout | Bounded retry with backoff |
| Throttling | HTTP 429, quota exceeded | Honor `Retry-After`, cut rate |
| Transient dependency | 502/503, active failover | Circuit breaker and retry budget |
| Permanent validation | Bad payload/schema | Do not retry; quarantine/DLQ |
| Business rejection | Order canceled, limit exceeded | Final disposition per contract |
| Authorization | Permission denied | Fix permissions properly; never retry with elevated rights |
| Unknown outcome | Post-side-effect timeout | Reconcile first |
| Resource saturation | DB pool exhausted, queue full | Backpressure, lower concurrency; instant retries worsen load |

Never retry permanent failures or hammer an overloaded dependency.

### 8.2. Exponential Backoff and Jitter

Illustrative policy:

```text
delay = random(0, min(cap, base * 2^attempt))
next_attempt_at = now + delay
```

Full jitter stops synchronized retry waves across workers. Equal or decorrelated jitter also works when tested. Whenever providers return `Retry-After`, honor that minimum delay per contract without adding load early.

### 8.3. Retry Budgets and Deadlines

Retry policies should bound:
- Max attempts per logical operation.
- Total elapsed time.
- Max retries hitting a dependency per window.
- Retry ratio relative to original operations.
- Total scheduled retries / backlog depth.
- Business deadlines and expiry.
- Concurrency/rates during retries.

Scope retry budgets by service, dependency, tenant, or job class. When budgets exhaust, pause/trip circuit breakers or route to DLQ/manual review per policy.

### 8.4. Prevent Nested Retries Across Layers

If HTTP client retries 3×, gateway retries 3×, and worker retries 3×, one logical operation can trigger up to 27 downstream attempts in the worst case. Enforce a **cross-layer retry owner/budget**, propagating deadlines and attempt contexts while tracking prior-hop retries.

### 8.5. Never Retry While Dependencies Remain Unhealthy

Circuit breakers block calls to failing dependencies. Keep half-open probes bounded and choose safe operations. Never use large replay batches as provider health checks. Resume traffic/retries only once:
- Provider/DB health is verified.
- Quotas and latency show headroom.
- Retry queues will not burst.
- Idempotency/operation ledgers remain valid.

## 9. DLQs, Poison Messages, and Redrives

### 9.1. DLQs Are Accountable Quarantine Zones

Every DLQ entry needs:
- Logical operation / event ID.
- Original topic / partition / offset.
- Payload / schema version or secure reference.
- Last error and attempt history.
- Side-effect status: NOT_STARTED / SUCCEEDED / UNKNOWN.
- Tenant / business scope.
- Entry timestamp and age.
- Owner, reason, and disposition deadline.

DLQs are not terminal business states. Messages resolve only upon approved final disposition and audit.

### 9.2. Redrive Procedure

1. Group messages by root cause, schema, and dependency.
2. Confirm the original bug is fixed and regression tests pass.
3. Check current business state, idempotency, and duplicates.
4. Build a fixed-ID batch manifest.
5. Dry-run and verify counts/exclusions.
6. Redrive a small batch under tight rate/concurrency caps.
7. Watch outcomes, retries, DLQ recurrence, dependencies, and user impact.
8. Reconcile unknowns/side effects.
9. Expand only when gates pass; log audits and owners.

Never redrive an entire DLQ merely because live error rates dropped. Older messages may carry bad payloads, stale schemas, or expired business intents.

### 9.3. Poison Messages

Poison messages consistently break handlers due to payloads, schemas, invariants, or bugs. Handle by:
- Capping attempts and quarantining.
- Preserving payloads/evidence per retention/security policy.
- Fixing parsers/consumers or adding migration adapters.
- Testing against representative fixtures.
- Determining whether backfills/transforms are needed.
- Redriving a small sample and verifying.
- If unrecoverable, getting business-owner approval for skip, compensation, or manual disposition.

Never drop critical events from partitions just to unblock consumers without logging the business gap.

## 10. Ordering, Partitions, and Concurrency During Replays

### 10.1. Replays Can Break Historical Ordering

Replaying onto separate queues or parallel consumers can deliver older events after newer ones:
- Order version 12 replays after version 13.
- Payment captured arrives after refund.
- Inventory reserve executes after release.
- Entitlement revoke arrives after a newer grant.

Establish whether ordering is required and at what scope: global, partition, aggregate, account, order, or unordered.

### 10.2. Version Guards and Sequences

Consumers check:
- Current aggregate version.
- Event sequence / offset.
- Causation / parent event.
- Expected prior state.
- Timestamps only if contracted; never substitute them for reliable sequences.

Outdated events can be idempotently skipped, handled via projection rebuilds from snapshots/offsets, or sent to manual review—never overwrite newer state with older payloads.

### 10.3. Parallel Replays

Higher concurrency speeds replays, yet risks:
- Breaking per-aggregate ordering.
- Increasing DB lock/connection contention.
- Race conditions in dedupe ledgers.
- Exceeding provider quotas.
- Allowing one tenant to monopolize resources.
- Raising retry amplification on shared dependencies.

Use per-partition/per-aggregate serial execution where needed, enforce global and per-dependency concurrency caps, and scale in steps.

## 11. Event Replays, Projection Rebuilds, and Compensations

### 11.1. Projection Rebuilds Differ from Re-Executing Side Effects

Replaying events to rebuild read models/projections can be safe when:
- Projections are rebuildable derived state.
- Consumers are deterministic and versioned.
- Target projections are isolated or have clean reset/checkpoint logic.
- Rebuilds emit zero emails, charges, shipments, or external webhooks.

If one handler updates projections and calls providers simultaneously, rebuilding projections triggers live side effects. Decouple pure projection consumers from side-effect handlers, or use strictly guarded replay modes.

### 11.2. Compensation Is Not Automatic Inversion

In Sagas, committed side effects may need compensation:
- Payment captured → refund.
- Inventory reserved → release reservation.
- Shipment created → cancel shipment if carrier allows.
- Access granted → revoke entitlement.

Compensations rarely restore exact prior state: refunds involve fees/delays; shipments may have left warehouses; sent emails cannot be unsent. Require dedicated business authorization, audits, and idempotency.

### 11.3. Never Replay Original Operations After Compensation

If a payment was captured and later refunded, replaying the capture event risks charging the customer again. Always inspect saga/operation states, compensation history, and current business intent before replaying. Compensations hold their own IDs linked via causation to original operations.

## 12. Coordinating Replay / Retry / Resume in Incident Command

### Step 1. Lock Goal and Operation Type

The IC clarifies whether the team is retrying an operation, replaying events, redriving a DLQ, resuming a task, or compensating. State expected business outcomes and duplication impact.

### Step 2. Define an Immutable Scope

Record service, environment, tenant, event/job type, time range, partition, schema version, operation IDs, and watermarks. Build a manifest; never rely on live dynamic queries.

### Step 3. Audit States and Side Effects

Cross-check operation ledgers, downstream references, business states, idempotency retention, sagas/compensations, and checkpoints. Separate ALREADY_DONE, SAFE, UNKNOWN, BLOCKED, and EXPIRED.

### Step 4. Assign Owners and Approvers

The IC coordinates. Service/DB/queue SMEs verify technical paths. Business/data/payment/security owners approve domain impacts. Name executors and observers; high-risk replays require independent observers.

### Step 5. Dry-Run and Approve

Inspect manifest counts, samples, duplicates/unknowns, schema compatibility, ordering, work estimates, and dependency rates. Record approvals, checksums, and stop/rollback conditions.

### Step 6. Execute a Small Batch

Use stable operation IDs/idempotency keys, fresh attempt IDs, dedicated replay run IDs, low rates/concurrency, and audits. For long tasks, verify checkpoints, leases, and fencing before resuming.

### Step 7. Monitor Leading Signals and Business Outcomes

Watch attempts/logical operation, terminal outcomes, unknowns, duplicates prevented, DLQ recurrence, queue age, checkpoint lag, stale worker/fence rejections, dependency saturation, and user SLIs.

### Step 8. Decide ADVANCE / HOLD / STOP / ROLLBACK

- **ADVANCE:** sample outcomes and safety gates pass; increase one step.
- **HOLD:** missing evidence, stale telemetry, or unresolved unknowns.
- **STOP:** hard safety breach, duplicates, wrong tenant, ordering corruption, or dependency saturation.
- **ROLLBACK:** halt batch/consumers and return to safe operating state where possible; note rollback does not undo already-committed external side effects.
- **RE-PLAN:** fix manifest, consumer, schema, or policy; re-approve if scope changes.

### Step 9. Reconcile and Close Operations

Reconcile local ledgers against downstream/providers and business states. Every UNKNOWN, duplicate, compensation, and DLQ needs final disposition, an owner, and audit trails. Never mark "attempt succeeded" as operation success without durable evidence.

### Step 10. Hand Off and Communicate

The IC logs verified counts, skipped counts, unknowns, blocked, DLQs, residual owners, deadlines, and reopen triggers. Distinguish "replay batch completed" from "business outcomes reconciled."

```mermaid
flowchart TD
    A[Incident requires processing old operations/events] --> B{Select operation}
    B --> C[Retry operation]
    B --> D[Replay manifest]
    B --> E[Redrive DLQ]
    B --> F[Resume checkpoint]
    B --> G[Approved compensation]
    C --> H[Check identity, attempts, errors, idempotency]
    D --> I[Snapshot scope, IDs, checksum, dry-run]
    E --> J[Root cause, schema, side effects, owner]
    F --> K[Durable checkpoint, lease, fencing]
    G --> L[Business auth, saga state, compensation key]
    H --> M[Classify SAFE / DONE / UNKNOWN / BLOCKED]
    I --> M
    J --> M
    K --> M
    L --> N[Execute separate offsetting action]
    M --> O{UNKNOWN or hard gate?}
    O -- Yes --> P[HOLD, reconcile or manual review]
    O -- No --> Q[Small batch with bounded rate/concurrency]
    P --> M
    Q --> R[Monitor business outcomes and dependencies]
    R --> S{Gates pass?}
    S -- No --> T[STOP/ROLLBACK and investigate]
    T --> P
    S -- Yes --> U{Eligible operations remain?}
    U -- Yes --> Q
    U -- No --> V[Reconcile, audit, IC handoff]
    N --> V
```

## 13. Hypothetical Case Study: Safely Replaying 2,400 Payment Operations

> **All system names, numbers, timestamps, thresholds, and decisions in this case are hypothetical for training.** Do not treat them as production configurations or default policies.

### 13.1. Context

A payment status consumer stalled during elevated provider latency. The broker redelivered a set of **2,400 logical payment operations**. Some provider calls may have committed before responses dropped. The team must restore payment and order states without double-charging customers.

Business invariants:
- Each logical payment capture executes at most once per operation key.
- Operations already confirmed by the provider must never resend as new captures.
- UNKNOWNs must reconcile prior to retrying.
- Payment and order states update with full audits/causation.
- Older replayed events must never overwrite newer payment states.

### 13.2. Dry-Run and Manifest

Manifest snapshot taken at hypothetical 09:00:

| Classification | Operations | Decision |
| --- | ---: | --- |
| ALREADY_DONE, confirmed by provider + ledger | 1,100 | Skip, do not replay |
| UNKNOWN, provider outcome unclear | 450 | HOLD, reconcile |
| SAFE_TO_REPLAY, zero side effects yet | 850 | Include in replay batch |
| **Total** | **2,400** | Immutable manifest |

Across the 450 UNKNOWNs, reconciling by provider reference/idempotency key showed:
- 320 operations were already accepted and captured by the provider; updated local ledger/order state without re-capturing.
- 130 operations showed zero side effects, and provider confirmed safe retry under the original idempotency contract.

Final replay-eligible set:

```text
850 + 130 = 980 operations
```

The 1,100 ALREADY_DONE and 320 confirmed UNKNOWNs remained untouched; only the 130 NOT_FOUND UNKNOWNs moved to SAFE_TO_REPLAY.

### 13.3. Manifest Contents and Pre-Run Checks

The manifest recorded:
- Replay run ID `payment-recovery-01`.
- 2,400 logical operation IDs and checksum.
- Original provider references/idempotency keys.
- Schema versions, tenant scopes, and original event times.
- ALREADY_DONE/UNKNOWN/SAFE_TO_REPLAY statuses.
- Exclusion list and rationale.
- Rate limit of 20 operations/min for the initial batch.
- Max in-flight 10, serialized per partition/aggregate where ordering applied.
- Named IC approver, payment SME, executor, observer, and scribe.
- Stop conditions: duplicate capture, broken payment/order links, provider 429s over budget, ledger mismatches, or unreconcilable unknowns.

Dry-run checked uniqueness of all 2,400 IDs, sample payloads, key retention, payment ledgers, provider references, and consumer versions—emitting zero side effects.

### 13.4. Small Sample Replay

The team selected 100 out of the 980 SAFE_TO_REPLAY items as a sample:
- 98 accepted by provider; local ledger recorded SUCCEEDED.
- 2 timed out; moved to UNKNOWN without creating new keys.
- Reconciliation confirmed both were accepted by provider; ledger updated to SUCCEEDED.
- Zero duplicate captures; original idempotency keys preserved.

Once the sample passed, the IC approved the remaining 880 operations. At 20 operations/min, theoretical runtime for the rest is 44 minutes assuming stable provider/ledger; actual runtime can lengthen due to retries, holds, and reconciliation.

### 13.5. Remaining Batch and Outcomes

Across the remaining 880 operations:
- 876 accepted by provider and logged successful in ledger.
- 4 timed out and moved to UNKNOWN.
- Reconciliation via the exact same key/reference confirmed all 4 were accepted; zero new captures sent.

Replay-eligible summary:

```text
98 + 2 + 876 + 4 = 980
```

All 2,400 operations:

| Initial Group | Final Result | Count |
| --- | --- | ---: |
| ALREADY_DONE | Preserved verified status | 1,100 |
| Initial UNKNOWN | 320 confirmed + 130 replay-eligible | 450 |
| Initial SAFE_TO_REPLAY | 850 replay-eligible | 850 |
| **Total logical operations** | **All holding reconciled final outcomes** | **2,400** |

Among the 980 replay-eligible items, 974 confirmed directly in attempt responses and 6 timed out before reconciling as committed. Zero new captures ran for the 1,100 previously completed items; zero new keys were generated for the 6 UNKNOWNs.

### 13.6. Hypothetical Timeline

| Time | Action | Evidence / Condition |
| --- | --- | --- |
| 09:00 | Snapshot manifest of 2,400 operations | Fixed snapshot, checksum, and scope |
| 09:05 | Dry-run and classification | 1,100 done, 450 unknown, 850 safe |
| 09:15 | Reconcile 450 unknowns | 320 accepted, 130 not found |
| 09:25 | IC approves sample batch of 100 | Idempotency and key retention verified |
| 09:30 | Sample finishes | 98 success responses, 2 unknowns |
| 09:35 | Reconcile 2 unknowns | Both confirmed accepted |
| 09:40 | IC approves remaining 880 batch | Sample and gates pass |
| 10:24 | 880 batch completes on schedule | 876 success responses, 4 unknowns |
| 10:35 | Reconcile 4 unknowns | All 4 confirmed accepted |
| 10:45 | Reconcile ledger, provider, and orders | 2,400/2,400 final outcomes |
| 10:50 | IC confirms replay scope complete | Zero unknowns left in manifest |

This hypothetical timeline is not an SLA. If provider reconciliation lags, never shorten windows or mark UNKNOWNs as FAILED just to hit a clock target.

### 13.7. Interrupted Task: Resuming the Export Separately

During the same incident, a 10,000-record export job suffered a worker restart. The checkpoint showed last committed sequence = 7,499; output manifest confirmed records 1–7,499 were durable. Record 7,500 had timed out after writing to object storage before updating the checkpoint.

The team did not blindly resume at 7,500:
1. Kept job UNKNOWN at chunk 7,500.
2. Queried object metadata/checksums and output ledger by stable chunk key.
3. Verified chunk 7,500 was written completely.
4. Committed checkpoint 7,500 via transaction/compare-and-set under a new fencing token.
5. New worker resumed from 7,501.
6. Old worker holding stale token gets rejected if it wakes up and attempts writes.
7. Verified final record counts, checksums, and output manifest.

Had chunk 7,500 lacked output, the worker would have reprocessed using the same chunk key. If output existed with a mismatched checksum, it would quarantine and investigate rather than overwriting blindly.

### 13.8. Decisions and Takeaways

- **Replay completed** only after all 2,400 manifest operations held reconciled final outcomes.
- UNKNOWNs must never retry prior to provider queries.
- Idempotency keys must stay stable across attempts and replays.
- Replay scopes require snapshots and checksums; never re-run dynamic selection queries.
- Resumes need durable checkpoints, output checks, and fencing.
- Payment and object storage side effects require dedicated reconciliation paths.
- Anything outside the manifest or still unclear requires an owner; never declare the whole system finished from one manifest.

## 14. Illustrative Queries and Metrics

Metrics/tables below are hypothetical examples. Verify semantics, units, cardinality, retention, audit coverage, and query cost first. Never run heavy queries against degraded databases.

### 14.1. Replay Manifest by Status

```sql
-- PostgreSQL-like pseudocode; bind :run_id and approved scope.
SELECT
    eligibility_status,
    COUNT(*) AS operations
FROM replay_manifest_items
WHERE replay_run_id = :run_id
GROUP BY eligibility_status
ORDER BY eligibility_status;
```

Manifest items must hold one row per logical operation per run with proper uniqueness constraints. Where one operation emits multiple effects, distinguish effect scope or track child items separately.

### 14.2. Finding Unreconciled UNKNOWNs

```sql
SELECT
    logical_operation_id,
    effect_name,
    idempotency_key,
    downstream_reference,
    last_attempt_at,
    replay_run_id
FROM operation_ledger
WHERE status = 'UNKNOWN'
  AND service_scope = :approved_scope
ORDER BY last_attempt_at
LIMIT :bounded_limit;
```

Keep queries scoped, indexed, and bounded. Never expose sensitive keys or provider references to unauthorized personnel.

### 14.3. Retry Amplification

```promql
sum by (dependency, job_class) (
  rate(operation_attempts_total[5m])
)
/
clamp_min(
  sum by (dependency, job_class) (
    rate(logical_operations_started_total[5m])
  ),
  1e-6
)
```

Numerator and denominator must match cohorts, dependencies, and logical operation semantics. Never divide attempts for one dependency by all jobs if only a subset call it.

### 14.4. UNKNOWNs, Duplicates, and Fencing

```promql
sum by (service, effect) (
  rate(operation_outcomes_total{outcome="unknown"}[5m])
)
```

```promql
sum by (service, effect) (
  rate(idempotency_duplicate_prevented_total[5m])
)
```

```promql
sum by (service, worker_pool) (
  rate(stale_fencing_token_rejected_total[5m])
)
```

Rising `duplicate_prevented` shows duplicate deliveries are occurring; that is not necessarily a bug when idempotency works, yet warrants checking the source. Stale fencing rejections mean an old worker attempted writes post-lease loss; inspect severity and recovery paths.

### 14.5. Checkpoint Age and Task Progress

```promql
max by (job_type, worker_pool) (
  time() - task_checkpoint_timestamp_seconds
)
```

Timestamp metrics must export reliably without going stale. Rising checkpoint age could mean idle jobs, dead exporters, or hung tasks; check worker heartbeats, leases, and job states.

## 15. Replay / Retry / Resume Runbook Template

This YAML is for training only, not production config:

```yaml
service: payment-processing
purpose: "TRAINING_ONLY"
operation_identity:
  logical_operation_id: "stable across retries and replay"
  idempotency_key: "stable per side effect and scope"
  attempt_id: "new for each execution"
  replay_run_id: "new for each approved replay"
preflight:
  manifest: "immutable snapshot with IDs and checksum"
  dry_run: "required"
  classify:
    - ALREADY_DONE
    - SAFE_TO_REPLAY
    - UNKNOWN
    - BLOCKED
    - EXPIRED
    - MANUAL_REVIEW
  reconcile_unknown: "required before retry"
execution:
  batch_size: "small approved sample"
  rate: "dependency-approved limit"
  max_in_flight: "service-specific"
  retry_budget: "bounded by attempts and elapsed time"
  backoff: "exponential with jitter; honor Retry-After"
  ordering: "preserve aggregate sequence where required"
resume:
  checkpoint: "durable and tied to input snapshot"
  lease: "time-bounded with heartbeat"
  fencing: "monotonic token enforced at write boundary"
  verify_output: "before advancing checkpoint"
safety:
  duplicate_effect: "hard stop and reconcile"
  wrong_tenant_or_scope: "hard stop"
  unknown_outcome: "hold, do not create new key"
  schema_mismatch: "quarantine"
  dependency_saturation: "pause or reduce rate"
approval:
  incident_commander: "local policy"
  business_owner: "required for high-impact side effects"
  executor: "named"
  observer: "independent for high-risk replay"
audit:
  manifest_checksum: "recorded"
  attempts_and_outcomes: "recorded"
  residual_owner: "required"
```

### 15.1. Replay Manifest Template

```text
Replay run ID:
Service / environment / tenant scope:
Source topic/table / partition / time range:
Snapshot watermark / selection query version:
Selected logical operation IDs / checksum:
Schema and consumer version:
ALREADY_DONE / SAFE_TO_REPLAY / UNKNOWN / BLOCKED / EXPIRED:
Excluded IDs and reasons:
Idempotency key scope / downstream reference:
Ordering and partition contract:
Dry-run counts / sample evidence / risk:
Rate / concurrency / batch size / stop conditions:
Approver / executor / observer / scribe:
T_apply / T_effective / end time:
Final outcomes / reconciliation / residual owner:
```

### 15.2. Resume Checkpoint Template

```text
Task ID / run ID / input snapshot version:
Last durable checkpoint / cursor / partition offset:
Last committed chunk / output reference / checksum:
Pending chunk / operation IDs / UNKNOWN effects:
Worker lease ID / lease expiry / fencing token:
Code version / schema version:
Resume eligibility / compatibility evidence:
New worker claim / new fencing token:
Reconciliation completed / output verified:
Resume cursor / T_apply / T_effective:
Final count / checksum / residual:
```

## 16. Communication and Handoff

### 16.1. During Controlled Replay

> The team is reprocessing a defined, pre-verified set of operations. Previously completed operations have been excluded; uncertain items are being reconciled prior to retrying. Processing rates are throttled within system and partner limits to prevent duplicate transactions.

### 16.2. When Holding Due to UNKNOWNs

> Several earlier requests did not receive confirmation responses, so we cannot yet determine whether their effects occurred. The team is reconciling references and states across relevant systems; these cases are held separately during verification to prevent duplicate execution.

### 16.3. When Resuming a Long Task

> Data processing has resumed from a verified durable checkpoint. The team is checking record counts, checksums, and outputs before confirming completion.

### 16.4. When a Batch Completes with Residuals

> The approved replay batch has reached reconciled outcomes. Certain out-of-scope or manual-review operations retain separate owners and deadlines; completing this batch does not mean all service tasks are closed.

Never publish operation IDs, payment references, idempotency keys, tenant identifiers, or sensitive payloads to unauthorized channels.

## 17. Blameless Postmortems and Game Days

### 17.1. Postmortem Questions

- Why did messages redeliver while workers could not tell whether side effects committed?
- Did ACKs, transactions, and checkpoints share clear boundaries?
- Were idempotency keys stable across retries/replays and still valid downstream?
- Could operation ledgers query UNKNOWNs reliably?
- Did replay selections use manifest snapshots, checksums, and exclusion reasons?
- Were new consumers compatible with historical schemas/event versions?
- Did replays break ordering or trigger unintended side effects?
- Could stale workers keep writing after lease expiration?
- Did nested retries multiply attempt counts?
- Did DLQs have owners, retention, and redrive policies?
- Was compensation confused with replay?
- Were any UNKNOWN/EXPIRED/BLOCKED residuals left unowned?
- Did alerts separate attempts, logical outcomes, duplicates prevented, unknowns, and stale checkpoints?

Never conclude merely "worker crash caused duplicates." Diagnose why transaction boundaries, operation identities, idempotency, fencing, or reconciliation failed to protect the system. Target design and process improvements so similar failures cannot produce the same fallout.

### 17.2. Verifiable Improvement Actions

| Finding | Improvement | Verification Method |
| --- | --- | --- |
| Post-commit timeout leaves UNKNOWN | Operation ledger + reconciliation API/reference | Timeout-after-commit fault test yields zero duplicates |
| Retries create new keys | Stable idempotency key per effect/scope | Multi-retry operation produces single side effect |
| Dynamic replay queries drift | Manifest snapshot, checksum, exclusions | Repeated dry-runs yield identical ID sets |
| Checkpoint advances too early | Atomic checkpoint/output or idempotent chunk ledger | Crash pre/post-commit and resume cleanly |
| Stale worker keeps writing | Lease + fencing token at write boundary | Pause old worker, claim new, stale write rejected |
| Poison message retries forever | Bounded attempts and quarantine | Replay faulty fixture; lands cleanly in DLQ |
| Historical schema breaks consumer | Contract tests / version adapters | Replay multiple schema versions in staging |
| Replay breaks ordering | Aggregate sequence/version guards | Inject out-of-order events |
| Nested retries multiply load | Shared retry owner/budget and deadline propagation | Fault injection measuring attempts/logical operation |
| Replaying compensated actions | Saga ledger and separate compensation IDs | Replay original operation post-refund with zero repeat effect |

### 17.3. Safe Replay and Resume Game Day

In sandbox/staging or an approved scope:

1. Create an event batch spanning ALREADY_DONE, SAFE, UNKNOWN, BLOCKED, and poison states.
2. Simulate provider commit followed by response timeout.
3. Require the team to produce a manifest snapshot, dry-run, and checksum.
4. Replay a small sample; verify unchanged idempotency keys and fresh attempt IDs.
5. Inject a duplicate delivery; confirm deduplication blocks it and audits increment.
6. Kill a worker between side effect and checkpoint; require UNKNOWN classification.
7. Expire a lease and start a new worker with a higher fencing token; stale writes from the old worker must fail.
8. Introduce a schema change and redrive poison messages post-consumer fix.
9. Inject provider 429s and nested retries; team must throttle, honor `Retry-After`, and respect budgets.
10. Simulate a completed compensation followed by replaying the original operation; team must catch the duplication risk.
11. Reconcile ledgers/providers/outputs; record residuals and postmortem.

Never replay real payments, fire real webhooks, or touch live production customers in game days without explicit authorization, scope, stop conditions, and approved rollback.

## 18. On-Call Checklist

- [ ] Clearly identified whether the action is retry, replay, redrive, resume, or compensation.
- [ ] IC documented business goals and operation scope.
- [ ] Verified stable logical operation IDs, event IDs, and idempotency keys.
- [ ] Generated separate attempt IDs and replay run IDs without altering operation identity.
- [ ] Manifest includes snapshot/watermark, IDs, checksum, included/excluded counts, and owners.
- [ ] Dry-run triggered zero side effects and produced sample evidence.
- [ ] Skipped ALREADY_DONE; held UNKNOWN separately; dispositioned BLOCKED/EXPIRED.
- [ ] Provider/downstream idempotency retention remains active or reconciliation path exists.
- [ ] Operation ledger aligns with business state.
- [ ] Schema/consumer compatibility and ordering/partition contracts satisfied.
- [ ] Checkpoints tie to input snapshots, durable outputs, and code/schema versions.
- [ ] Leases/fencing tokens block stale worker writes post-resume.
- [ ] Retry policy classifies errors with max attempts, deadlines, budgets, and jitter.
- [ ] `Retry-After`, circuit breakers, and backpressure honored.
- [ ] No uncoordinated nested retries exceeding agreed budgets.
- [ ] DLQ/poison items have root cause, owner, and approved redrive batches.
- [ ] Compensations treated as separate operations, never blindly replayed alongside originals.
- [ ] Initial batches are small, rate/concurrency-bounded, with clear stop conditions.
- [ ] Monitored logical outcomes, attempts, unknowns, duplicates, dependencies, and user SLIs.
- [ ] Every UNKNOWN reconciled or handed off with an owner; never faked as success/failure.
- [ ] Final outcomes audited and IC confirmed within exact scope.
- [ ] Residuals, ETAs, owners, and re-escalation conditions clearly communicated.

## 19. Self-Check Exercises and Suggested Answers

**Exercise 1 – Timeout after capture.** Payment provider timed out yet may have captured funds. Should you retry with a new idempotency key?

**Hint:** No. Keep UNKNOWN and query provider/ledger using operation reference or original key. A new key risks a second capture.

**Exercise 2 – At-least-once.** Broker delivers the same message three times. What must the consumer guarantee?

**Hint:** Same logical operation ID and side-effect key; duplicate deliveries produce zero duplicate business effects. Attempt IDs differ and audits remain complete.

**Exercise 3 – Replay selection.** A query picking "all failed events in 7 days" runs twice. Why might the replay set differ?

**Hint:** Data mutates between runs: new events arrive, statuses update, or retries succeed. Use snapshots/watermarks and immutable manifests.

**Exercise 4 – Checkpoint before output.** Worker writes cursor 500 then crashes before saving record 500 output. Is resuming from 501 safe?

**Hint:** No. Record 500 is skipped. Advance checkpoints only after durable output or via idempotent recovery.

**Exercise 5 – Output before checkpoint.** Worker sends a webhook cleanly then crashes before saving its checkpoint. How should it resume?

**Hint:** Reuse the exact idempotency key and query/reconcile downstream before resending. Never mint a new operation key.

**Exercise 6 – Expired lease.** An old worker pauses long enough for a new worker to claim and resume the job. How do you block the old worker from writing when it wakes?

**Hint:** Enforce monotonic fencing tokens at the write boundary; lease timeouts alone are insufficient.

**Exercise 7 – Nested retries.** Client, gateway, and worker each retry up to 3 times. How many downstream attempts could occur?

**Hint:** Worst case `3 × 3 × 3 =` **27 attempts** for one logical operation. Enforce cross-layer retry budgets and deadlines.

**Exercise 8 – HTTP 429.** Provider returns `Retry-After: 60s`. Should workers retry after 5s because the batch is behind?

**Hint:** No. Honor `Retry-After`/contracts, lower concurrency, and protect quotas. Early retries worsen throttling.

**Exercise 9 – Permanent error.** Messages always fail parsing due to an unsupported schema version. Should you retry every minute?

**Hint:** No. Quarantine/DLQ, fix the consumer or add a version adapter, contract-test, then redrive a small batch.

**Exercise 10 – Unqueryable UNKNOWN.** Provider lacks a query API, callbacks haven't arrived, and local ledgers lack proof. Action?

**Hint:** Keep UNKNOWN and use formal reconciliation paths/settlement reports or manual review. Never guess and retry.

**Exercise 11 – Projection replay.** Replaying events to rebuild a read model when the handler also sends emails. Risk?

**Hint:** Replays will re-send duplicate emails. Separate projection consumers from side-effect handlers or run inside guarded, verified replay modes.

**Exercise 12 – Old events.** Version 12 replays after version 13. How do you prevent overwriting state?

**Hint:** Aggregate version/sequence guards, ordering contracts, and stale-event handling; never rely solely on wall-clock timestamps.

**Exercise 13 – DLQ redrive.** Parser fixed for a poison payload, with 10,000 messages sitting in DLQ. Redrive all immediately?

**Hint:** No. Test fixtures, create a manifest snapshot, run a small sample batch, rate-limit, and check duplicates/side effects before scaling up.

**Exercise 14 – Idempotency retention.** Provider retains keys 24 hours; DLQ redrives may happen 7 days later. Can you assume reusing the key blocks duplicates?

**Hint:** No. Check local ledgers, provider references, reconciliation, or manual review; downstream keys may have expired.

**Exercise 15 – Compensation.** Payment captured then refunded. Is replaying the old capture event safe?

**Hint:** No. Check saga/compensation states; replaying capture risks charging again. Compensations are distinct operations linked by causation.

**Exercise 16 – Manifest math.** Manifest has 2,400 operations: 1,100 ALREADY_DONE, 450 UNKNOWN, 850 SAFE. Post-reconcile, 320 UNKNOWNs were accepted and 130 NOT_FOUND. How many are replay-eligible?

**Hint:** 850 + 130 = **980 operations**. The 1,100 and 320 remain marked done; never replay them.

**Exercise 17 – Sample batch.** Out of 100 replayed operations, 98 returned success and 2 timed out. Can you conclude 98 succeeded and 2 failed?

**Hint:** 98 succeeded if durable ledgers confirm; the 2 are UNKNOWN pending reconciliation. Timeouts do not equal failures.

**Exercise 18 – Resume checksum.** Checkpoint says chunk 7,500 finished, yet output checksum mismatches. Resume from 7,501?

**Hint:** No. Quarantine the chunk/job, reconcile inputs/outputs and ledgers; never ignore checksum mismatches.

**Exercise 19 – Rising duplicate-prevented.** The `duplicate_prevented` metric climbs during replay. Did the replay create duplicate side effects?

**Hint:** Not necessarily. It likely shows idempotency blocking duplicate deliveries. Investigate the duplicate source and verify downstream ledgers.

**Exercise 20 – Task completion.** Replay batch finishes, yet 12 UNKNOWNs lack provider reconciliation. Can the incident scope be marked complete?

**Hint:** No. Log batch execution completed while business reconciliation remains open; retain owners, deadlines, and re-escalation rules.

**Exercise 21 – Rate / concurrency.** Replay batch pushes DB pool wait and provider 429s past gates. Decision?

**Hint:** STOP/HOLD, lower rate/concurrency, or pause the dependency lane; never push forward just because a batch is underway.

**Exercise 22 – Event ID vs. operation ID.** One event validly triggers two side effects: reserve inventory and send notification. Should both share one idempotency key?

**Hint:** Keys must distinguish operation/effect/scope—e.g., separate keys for reserve and notification sharing the same logical operation/causation. Reusing one key risks dropping the second effect.

**Exercise 23 – Fencing.** Stale worker holds token 41; new worker gets token 42. Stale worker tries committing checkpoint with token 41. Right outcome?

**Hint:** Write rejected at storage boundary because token is stale. Log audit and reconcile any prior side effects if applicable.

**Exercise 24 – Communication.** Draft a short update when operations time out and the team is reconciling prior to retrying.

**Hint:** "Several earlier requests did not receive confirmation responses, so we cannot yet conclude whether their effects occurred. The team is reconciling reference IDs across related systems; these items are held separately during verification to avoid duplicate execution."

---

**Key Takeaway:** **Safely handling replays, retries, and interrupted tasks** begins with the identity and true state of each logical operation. Replays require immutable manifests and dry-runs; retries require error classification, budgets, deadlines, and backoff; resumes require durable checkpoints, leases, and fencing; UNKNOWNs require reconciliation; redrives require root-cause fixes and owners; compensations require dedicated business approval. Keep idempotency keys stable across attempts, protect ordering, and cap rates/concurrency. The Incident Commander confirms only evidence-backed outcomes, logs residuals, and hands off with clear owners and deadlines so recovery never causes duplicate side effects or another incident.
