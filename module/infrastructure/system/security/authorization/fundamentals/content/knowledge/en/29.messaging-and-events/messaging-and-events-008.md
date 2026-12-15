# Replay authorization: controlling permissions when replaying messages and events

A SaaS platform processes invoices per tenant. At 09:00, Lan holds permission to approve invoice `INV-42` in tenant `T1`, performs the approval successfully, and the system emits an `invoice.approved` event. A week later, the operations team needs to replay events to rebuild a reporting table. During that week, Lan's role was revoked, authorization rules changed, and the invoice may have been refunded. **Does replaying the old event require Lan to still hold approval permission today?** Should replay be allowed to resend emails, issue bank transfers, or update business state a second time?

This is the problem of **Replay authorization**: determining **who may request**, **who may execute**, **which events/tenants/resources may be read and replayed**, **which processing destinations may receive the data**, and **which types of side effects consumers may produce**. Replay must never become a bypass around current access controls, resurrect revoked grants, or re-execute sensitive actions from historical events.

In this lesson, **replay** means intentionally reprocessing one or more existing messages/events: from an event store, retained topic, dead-letter queue (DLQ), archive, or historical log. This differs from **automatic retry** of a failed delivery, even though both flows share duplication and permission-boundary risks.

The **Replay authorization** lesson belongs to the **Messaging and events** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We apply the **subject – action – resource – context** model, combining RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, policy management, auditing, and access testing to understand safe replay from an authorization perspective.

> **Principle:** A past event can be **evidence of what happened**; it is not an **access token** or permanent permission. Every operation—reading archives, scheduling replays, republishing, processing at consumers, and producing side effects—requires an **authorization decision at the appropriate boundary**. For projection rebuilds, never confuse **confirming historical behavior was valid** with **granting fresh authority to re-execute business commands**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **event replay**, **message retry**, **DLQ redrive**, **projection rebuild**, and **business command re-execution**.
2. Identify the principals in a replay flow: **original actor**, producer service, replay requester, reviewer, replay executor, consumer service, and represented principal.
3. Design permissions for `events:replay-request`, `events:replay-approve`, `events:read-history`, `events:publish-to-target`, and actual consumer operations.
4. Define boundaries by tenant, event type, stream, resource, sequence/time range, destination, purpose, and data classification.
5. Distinguish **the original event's authorization evidence** from **current permissions of the replayer/consumer**, handling policy changes, revoked grants, retention, and current data conditions.
6. Apply PEP/PDP/PIP, integrity, idempotency, transactions, authorization fences, auditing, and tests to stop unauthorized replays and duplicate side effects.

## 2. Events, messages, retries, and replays are not the same

A message may carry a **command** requesting an action or an **event** describing something that already occurred. That semantic difference directly shapes replay authorization.

| Kind | Meaning | Example | Consequence on reprocessing |
| --- | --- | --- | --- |
| **Command** | Requests performing an action | `ApproveInvoice(INV-42)` | Must evaluate permissions/conditions at **execution**; never re-run by default |
| **Domain event** | Committed business fact | `InvoiceApproved(INV-42)` | Can rebuild read models/history; must not automatically approve again |
| **Integration event** | Information sent to another system | `InvoiceApprovedForAccounting` | Consumer must know which side effects may repeat |
| **Delivery retry** | Broker/consumer re-receives message after transient error | Retry same event ID | May repeat multiple times; must be idempotent and keep authorization context |
| **Manual replay** | Operator replays a historical range | Replay 100 events of T1 | Needs dedicated **request and execute replay** permissions |
| **DLQ redrive** | Moves failed messages from DLQ back to consumer | Redrive parser errors | Needs checks on origin, destination, policy, and malicious payloads |
| **Projection rebuild** | Reads historical events to recreate read models | Rebuild invoice summary table | Must not re-send emails/transfer money without separate justification and rights |

### 2.1. Why do automatic retries also involve authorization?

Brokers commonly provide **at-least-once delivery**: a message may arrive multiple times after timeouts, consumer crashes, or retries. While some systems offer transactional guarantees within bounded scopes, **never infer “system-wide exactly once for all external side effects.”** If a handler sends an email and crashes before persisting completion, the email could go out a second time.

Retries are no excuse to skip policy. If a command was enqueued while a user held a role and is processed after that role was revoked, the consumer must enforce the defined **authorization-time contract**: re-evaluate at processing time, or rely on an execution grant/lease with explicit scope, expiry, and revocation.

### 2.2. Events are facts, not permission-opening instructions

```json
{
  "eventId": "evt_00042",
  "eventType": "invoice.approved.v1",
  "tenantId": "T1",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "occurredAt": "2026-11-20T02:00:00Z",
  "originalActorId": "usr_lan",
  "payload": {
    "invoiceId": "INV-42",
    "approvedAt": "2026-11-20T02:00:00Z"
  }
}
```

`originalActorId` helps trace what Lan did; it **does not prove** today's running consumer may wield Lan's permissions. `tenantId` inside an event **is not proof** the event truly belongs to T1 either if the source lacks integrity or the system fails to verify the envelope.

### 2.3. Replaying history to rebuild projections differs from re-running commands

```text
Valid history:
  t0: InvoiceApproved(INV-42) recorded as a fact.
  t1: Lan's role revoked; invoice state changes.
  t2: Accounting projection lost and needs rebuilding.

Right for projection rebuild:
  Verify original event and replay executor's history-read permission.
  Apply fact to a tenant-scoped read model.
  Do not call the approve-invoice API again.

Wrong:
  Convert InvoiceApproved into a current ApproveInvoice,
  attach actorId=Lan assuming Lan still has permissions,
  and re-execute payment/email/state transitions.
```

**Historical facts can still rebuild projections** even if Lan no longer holds the role today, provided the event source is trusted, retention allows it, and the replay operation is authorized. Revoking a role at `t1` does not erase valid facts from `t0`. However, if the consumer plans to trigger a **new side effect**, current policy for that side effect is mandatory.

## 3. Principals and trust boundaries in a replay

A complete flow typically has at least five distinct roles:

| Principal | Example | Permissions to check |
| --- | --- | --- |
| **Original actor** | Lan who approved invoice at t0 | Historical authorization evidence of original action |
| **Producer** | Invoice service emitting events with integrity | Permitted to emit this event type for that tenant/resource |
| **Replay requester** | Binh (on-call) requesting rebuild | Holds `events:replay-request` within tenant/type/range scope |
| **Replay approver** | An approving sensitive jobs | Holds `events:replay-approve`, SoD from requester per policy |
| **Replay executor** | Worker with service identity `replay-worker` | Permitted to read source and write **only to approved destination** |
| **Consumer** | Analytics projection builder | Permitted to process event type/tenant and write projection only |

Do not collapse all roles into a single `userId` variable. A worker holding credentials to read multiple event stores must not turn into customer business authority. Support staff permitted to open a replay dashboard must not automatically view sensitive payloads across all tenants.

### 3.1. Authenticated subject vs represented subject

When Binh clicks “Replay from sequence 100 to 200” in the admin UI, the **request actor** is Binh. When the replay service runs as service account `replay-worker`, the **executing actor** is the worker. The event may carry `originalActorId=Lan`—that is the **original event's subject**, not the actor requesting or executing the replay.

Audits should capture fields such as:

```text
replayRequestedBy = usr_binh
replayApprovedBy  = usr_an
replayExecutedBy  = svc_replay_worker
originalActorId   = usr_lan
tenantId          = T1
eventId           = evt_00042
```

Recording `updatedBy=Lan` for a new side effect at t2 is false attribution if Lan took no action at t2. For projections merely reconstructing historical state, data metadata can record the original actor while operational audits **explicitly record replay provenance**.

### 3.2. Where do PEP, PDP, PIP, and PAP sit?

```mermaid
flowchart TD
    A[Operator requests replay] --> B[PEP: verify requester/action/scope]
    B --> C[PDP: replay policy, approval, SoD]
    D[PAP: policy version, action/type/destination allowlist] --> C
    E[PIP: actor, tenant, ticket, resource, grants] --> C
    C -->|DENY/error| X[Block, audit without enqueueing]
    C -->|PERMIT| J[Scoped/expiring/versioned replay job]
    J --> W[Executor authenticates service identity]
    W --> Q[PEP: verify job and event-read permission]
    Q -->|DENY/error| X
    Q -->|PERMIT| V[Verify event integrity/tenant/type/range]
    V --> K[Consumer PEP: authorize destination/effect]
    K -->|DENY| X
    K -->|PERMIT| P[Controlled, idempotent projection/side effect]
    P --> L[Audit actual outcome]
```

**There are at least two checkpoints:** when **scheduling the replay** and when the **worker actually executes**. If a replay job sits in a queue for hours, Binh's token, ticket, worker permissions, or policy may have changed. Never let an unverified `approved=true` flag in a queue payload act as a permanent license.

## 4. Authorization model for requesting a replay

A replay job must be treated as a **privileged resource** with explicit scope:

```text
ReplayJob {
  id:                  "rpl_001"
  tenantId:            "T1"
  sourceStream:        "invoice-events"
  allowedEventTypes:   ["invoice.approved.v1"]
  fromSequence:        1000
  toSequenceExclusive: 1200
  destination:         "analytics-invoice-projection"
  mode:                "REBUILD_PROJECTION"
  requestedBy:         "usr_binh"
  approvedBy:          "usr_an"
  notBefore:           2026-11-28T02:00:00Z
  expiresAt:           2026-11-28T03:00:00Z
  maxEvents:           200
  policyVersion:       "replay-v4"
}
```

**Safe design:** selections of tenant, source, event types, sequence/time range, destination, and mode must be **verified server-side**. Clients can submit proposals, yet must never self-declare `approvedBy`, `policyVersion`, `isPlatformAdmin`, or `forceReplay=true`.

### 4.1. Permissions that must be separated

| Permission | Meaning | Does not grant |
| --- | --- | --- |
| `events:replay-request` | Create bounded replay requests | Self-approving or running any job |
| `events:replay-approve` | Approve replays per policy | Automatically reading all payloads |
| `events:read-history` | Read event history in right tenant/type/range | Creating business side effects |
| `events:replay-execute` | Worker allowed to execute active jobs | Expanding tenant/range/destination |
| `events:publish-to-target` | Emit data to permitted destinations | Arbitrarily publishing to other topics |
| `projection:rebuild` | Write projection within scope | Calling `payment:transfer` or `invoice:approve` |
| `events:replay-cancel` | Stop/revoke replay jobs | Deleting audit logs or source events |

Do not use a blanket `event_admin` or `replay:any` role as a system-wide bypass. RBAC determines who can request/approve; ABAC and object/tenant constraints bound each job.

### 4.2. Scoping by tenant, type, range, destination, and mode

Holding `events:replay-request` in `T1` does not allow replaying `T2` events. Reading `invoice.approved` does not mean reading `user.password-reset` or `billing.payout-changed`. Destination `analytics-invoice-projection` does not allow publishing to `payment-command-topic`.

In shared event stores, **source offsets/sequences are not tenant scopes**. A range `[1000,1200)` may interleave T1 and T2; the executor must apply a **per-event tenant filter** from integrity-verified metadata rather than picking a range and assuming every message belongs to T1.

### 4.3. Permission to replay is not permission to view payloads

An operator may be allowed to **trigger a replay from an approved template** without opening event PII contents. Dashboards should show minimal metadata: tenant alias, event count, status, policy/ticket, time range. Viewing raw payloads needs `events:read-history` plus field/data-classification policies, never inferred from `events:replay-request`.

### 4.4. Replay mode must be explicit

| Mode | Goal | Side-effect rules |
| --- | --- | --- |
| `REBUILD_PROJECTION` | Rebuild read models from committed events | **No** emails, transfers, or command calls |
| `REDELIVER_INTEGRATION` | Re-send events to registered downstreams | Allowlisted targets/consumers only; side effects must be policy-permitted |
| `RETRY_FAILED_COMMAND` | Reprocess a previously failed command | **Evaluate execution-time authorization** or valid lease; not a fact replay |
| `DRY_RUN` | Simulate and estimate impact | Zero side effects; restrict payloads and logging |

Switching from `DRY_RUN` to `REDELIVER_INTEGRATION` or changing the destination must be treated as **changing permission scope**, not toggling a harmless option.

## 5. Original historical permissions vs current permissions at replay

This is the easiest point to confuse:

**Question A:** Does `InvoiceApproved` genuinely reflect a valid action at `occurredAt`?  
**Question B:** Does today's replay request have permission to read, forward data, and trigger which side effects?

The two questions **do not necessarily share the same answer and cannot substitute for each other**.

### 5.1. Historical evidence is preserved

When the invoice service approved a transaction at t0, the **approval-time PEP** checked Lan's permissions, tenant, invoice status, SoD, limits/MFA, and committed state and event via transactions/outboxes. History can store **policy version/decision IDs** for auditing.

```text
t0: PEP checks original action -> PERMIT.
    Transaction commits invoice.approved; outbox event durably recorded.

t1: Lan's approver role is revoked.

t2: Replay job rebuilds projection reading InvoiceApproved.
    No need to pretend Lan still holds approve rights at t2.
    Must verify the event is an integrity-verified historical fact
    and the replay worker is allowed to read/write the projection today.
```

If historical audits reveal the original event was unauthorized or unverified, never quietly treat it as valid. Route to **quarantine/incident review** rather than rewriting history by slapping a fresh `PERMIT` on it today.

### 5.2. Do not use past events as access tokens

Fields like `originalActorId`, `originalRoles`, `authorizationDecision=PERMIT`, and `approved=true` can be **historical metadata** when emitted by trusted sources. They **grant no future authority** to workers, consumers, or the original actor.

```ts
// WRONG: attaching current rights via historical actor to re-invoke command.
await approveInvoice({
  actorId: event.originalActorId,
  invoiceId: event.resourceId,
  isAuthorized: event.metadata.originalDecision === "PERMIT",
});

// Right idea for projection rebuild:
await projectionReducer.applyVerifiedHistoricalFact({
  event,
  replayJobId: verifiedJob.id,
  destination: verifiedJob.destination,
});
```

With reducers, enforce writes to the **exact projection** and idempotency. With new commands/side effects, require independent authorization at execution time.

### 5.3. What if policies changed between t0 and t2?

| Situation | Correct interpretation |
| --- | --- |
| Lan's role was valid at t0, revoked by t2 | Does **not** erase historical fact; projection replay may remain valid |
| At t2 worker lacks `events:replay-execute` | **DENY** replay at t2 even if job was scheduled at t1 |
| New policy bans replaying PII into analytics | **DENY** or mask/filter per current policy |
| At t2 invoice was already refunded | Do not re-emit `ApproveInvoice`; reducer applies facts in stream order per semantics |
| Original event is forged / lacks integrity | Quarantine; do not trust `originalActorId`/`approved` |
| At t2 wanting to re-send confirmation email | Needs separate notification permissions, mode, dedup, and controls |
| Data subject to erasure/retention limits | Obey retention/redaction/erasure policies; replay must never resurrect deleted data |

**There is no simplistic rule like “always use event-time policy” or “always use current policy” for every case.** Reconstructing committed facts, granting history read access, transferring data between systems, and creating new side effects are distinct operations with distinct policies and consistency requirements.

### 5.4. Original authorization evidence differs from replay authorization decision

```text
Original event provenance:
  originalActorId, originalAction, sourceService
  occurredAt, eventId, originalAuthzDecisionRef
  originalPolicyVersion, signature/integrity/provenance

Today's replay decision:
  requester, approver, executor, consumer
  requestedTenant/stream/type/range/destination/mode
  currentPolicyVersion, currentGrant/approval/expiry
  currentDataHandlingRules, sideEffectPolicy
```

An authorized replay request might **still be forbidden from exposing the full event payload** due to current field/retention policies. Conversely, a validly stored historical event does not let an arbitrary operator create a replay job.

## 6. Threat model: how can replays bypass permissions?

| Attack vector / flaw | Consequence | Defense |
| --- | --- | --- |
| T1 operator requests replay of topic containing T2 | Cross-tenant data leak | Scope tenant both when selecting events and when consuming |
| Editing `tenantId` in envelope lacking integrity | Consumer writes to wrong tenant | Provenance and trustworthy tenant/resource lookups |
| Client sends `approved=true` in job payload | Bypasses approval | Load grants/jobs from authoritative server store |
| Replaying `InvoiceApproved` to payment command handler | Second disbursement/approval | Mode/destination allowlists; never map facts to commands |
| Re-enqueueing from DLQ to arbitrary topic | Bypasses topic ACLs | Source/destination PEPs + service identities |
| Replaying events of a departed tenant member | Treats historical role as current role | Separate original actor from current executor |
| Event holds old PII redacted from projection | Restores sensitive data | Current retention/redaction/erasure and field policies |
| Replaying with overly powerful actor/service credential | Confused deputy | Scope-specific IAM, consumer and service PEPs |
| Non-idempotent consumer | Repeated emails, charges, webhooks | Dedupe, transactional side-effect guards, audit |
| Job created before revocation, worker runs after | Uses stale approval | Revalidate/epoch/expiry at execution |
| Unbounded/unlimited event replay | DoS, cost, data exfiltration | Max events/time/rate/quotas, approvals, monitoring |
| Reusing `eventId` across two tenants | Colliding dedup, dropped events, or leaked state | Identity keys scoped by stream/tenant/consumer/effect |

Notably, **event replays can cause risk even when payloads are untampered**. For instance, sending an old fact to a **new consumer** authorized to issue payouts, or processing an old event under a **broader new policy**, can create side effects unintended at initial commit.

## 7. Data model for event store and replay jobs

A reliable design separates **original events**, **replay requests**, **authorizations/approvals**, **execution progress**, and **per-consumer outcomes**. Cramming everything into a client-supplied payload invites unverified scope changes.

### 7.1. Illustrative PostgreSQL schema

```sql
-- Event history written by trusted producers/outboxes, never accepting raw
-- events from users via a replay request API.
CREATE TABLE event_history (
  event_id VARCHAR(96) PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  source_stream VARCHAR(96) NOT NULL,
  sequence_no BIGINT NOT NULL,
  event_type VARCHAR(96) NOT NULL,
  resource_type VARCHAR(48) NOT NULL,
  resource_id VARCHAR(96) NOT NULL,
  original_actor_id VARCHAR(96),
  occurred_at TIMESTAMPTZ NOT NULL,
  payload JSONB,
  payload_digest VARCHAR(128) NOT NULL,
  original_policy_version VARCHAR(96),
  retention_state VARCHAR(20) NOT NULL,
  UNIQUE (source_stream, sequence_no),
  CHECK (sequence_no >= 0),
  CHECK (retention_state IN ('AVAILABLE', 'REDACTED', 'PURGED')),
  CHECK ((retention_state = 'AVAILABLE' AND payload IS NOT NULL)
         OR retention_state = 'REDACTED'
         OR (retention_state = 'PURGED' AND payload IS NULL))
);

CREATE TABLE replay_jobs (
  job_id VARCHAR(96) PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  source_stream VARCHAR(96) NOT NULL,
  event_type VARCHAR(96) NOT NULL,
  from_sequence BIGINT NOT NULL,
  to_sequence_exclusive BIGINT NOT NULL,
  destination VARCHAR(96) NOT NULL,
  mode VARCHAR(32) NOT NULL,
  requested_by VARCHAR(96) NOT NULL,
  approved_by VARCHAR(96),
  reason_ref VARCHAR(96) NOT NULL,
  state VARCHAR(20) NOT NULL,
  not_before TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  max_events BIGINT NOT NULL,
  policy_version VARCHAR(96) NOT NULL,
  job_version BIGINT NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (mode IN ('REBUILD_PROJECTION',
                  'REDELIVER_INTEGRATION', 'DRY_RUN')),
  CHECK (state IN ('PENDING', 'APPROVED',
                  'RUNNING', 'COMPLETED', 'REVOKED', 'FAILED')),
  CHECK (from_sequence >= 0 AND
         to_sequence_exclusive > from_sequence),
  CHECK (max_events > 0),
  CHECK (not_before < expires_at),
  CHECK (job_version > 0),
  CHECK (approved_by IS NULL OR approved_by <> requested_by)
);

CREATE TABLE replay_effect_ledger (
  consumer_id VARCHAR(96) NOT NULL,
  projection_generation VARCHAR(96) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  event_id VARCHAR(96) NOT NULL,
  effect_kind VARCHAR(64) NOT NULL,
  completed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (
    consumer_id, projection_generation, tenant_id, event_id, effect_kind
  )
);
```

**Schema is illustrative only.** `payload` can be `NULL` after data erasure; when `REDACTED`, it may hold filtered fields or no payload. Retaining digests/metadata must also obey retention policies. A single-row `CHECK` does not prove `approved_by` holds approval permission, the approval is still active, original event integrity holds, the event matches the tenant, or source/destination are permitted. Nor does it guarantee contiguous sequences in `event_history`. Those require PDP/PIP and clearly bounded transactions/services.

`projection_generation` allows an intentional rebuild to re-apply facts into **a new projection generation**. Never use a lone `eventId` as a system-wide dedupe key: multiple distinct consumers may legitimately consume the same event, whereas one consumer must not execute the same side effect twice within a generation.

### 7.2. Why track retention state?

Events carrying personal data may be redacted or purged under data-lifecycle and legal policies. Replays must obey those states:

- `AVAILABLE`: readable if current authorization/data policies allow.
- `REDACTED`: use only redacted or projection-safe contents; never restore original payloads from backups against policy.
- `PURGED`: payload may no longer be consumed; if needed for audits, retain permitted metadata only per policy.

A valid historical event at t0 never grants permission to **restore erased PII** at t2. That distinguishes preserving historical facts from protecting current data.

### 7.3. Querying events to replay must filter by tenant at the source

```sql
SELECT event_id, tenant_id, source_stream, sequence_no,
       event_type, resource_type, resource_id,
       occurred_at, original_actor_id, payload,
       payload_digest, retention_state
FROM event_history
WHERE tenant_id = :verified_job_tenant_id
  AND source_stream = :verified_job_source_stream
  AND event_type = :verified_job_event_type
  AND sequence_no >= :verified_from_sequence
  AND sequence_no < :verified_to_sequence_exclusive
  AND retention_state = 'AVAILABLE'
ORDER BY sequence_no ASC;
```

Every parameter prefixed with `verified_` comes from the **server-verified replay job**, never from worker or message bodies/headers. For multi-tenant streams, source-side tenant filtering is essential; when consumers receive each event, they must still **re-verify the envelope** to catch mapping bugs, poisoned data, or query errors.

Note: `LIMIT 200` alone does not prove a job processed at most 200 events if run across multiple pages or retries. Track **total events processed per job**, sequence bounds, payload sizes, quotas, duration, and pagination consequences.

### 7.4. Approvals and state transitions must be atomic

Example transitioning a job from `PENDING` to `APPROVED` with optimistic concurrency:

```sql
UPDATE replay_jobs
SET state = 'APPROVED',
    approved_by = :verified_approver_id,
    job_version = job_version + 1
WHERE job_id = :job_id
  AND state = 'PENDING'
  AND job_version = :expected_job_version
  AND requested_by <> :verified_approver_id;
```

**Verify affected row count** and write durable audit/outbox records per contract. SQL only enforces selected data invariants: the approver's `events:replay-approve` permission, ticket, organizational SoD, and job scope must be evaluated by policy within an appropriate consistency boundary.

When cancelling/revoking a job, increment `job_version` and ensure workers stop creating side effects violating the revocation. Enforce state or version **at execution**, not only at enqueue.

## 8. TypeScript: PDP for replay requests and approvals

The example below applies a tight policy: users may only request replays **for tenants they administer**, on specific streams/types, capped at 200 events, within 60 minutes, in projection-rebuild mode. Approvers must differ from requesters and hold dedicated approval permissions. This is an **illustrative** policy, not a universal default.

### 8.1. Trusted data types

```ts
type ReplayMode =
  | "REBUILD_PROJECTION"
  | "REDELIVER_INTEGRATION"
  | "DRY_RUN";

type StreamName = "invoice-events" | "identity-events";
type EventType = "invoice.approved.v1" | "member.role-changed.v1";
type Destination =
  | "analytics-invoice-projection"
  | "security-audit-projection"
  | "external-accounting";

type VerifiedPrincipal = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  activeTenantIds: readonly string[];
  mfaVerifiedAtMs: number | null;
  replayPermissions: readonly (
    "events:replay-request" | "events:replay-approve"
  )[];
}>;

type ReplayProposal = Readonly<{
  tenantId: string;
  sourceStream: StreamName;
  eventType: EventType;
  fromSequence: number;
  toSequenceExclusive: number;
  destination: Destination;
  mode: ReplayMode;
  notBeforeMs: number;
  expiresAtMs: number;
  reasonRef: string;
}>;

type ReplayPolicy = Readonly<{
  version: string;
  maxEventsPerJob: number;
  maxLifetimeMs: number;
  supportedInvoiceDestination: Destination;
  allowExternalRedelivery: boolean;
}>;

type Decision =
  | { effect: "PERMIT"; policyVersion: string }
  | { effect: "DENY"; reason: string };

function hasRecentMfa(
  principal: VerifiedPrincipal,
  nowMs: number,
): boolean {
  const at = principal.mfaVerifiedAtMs;
  return at !== null && Number.isFinite(at) &&
    Number.isFinite(nowMs) && at <= nowMs &&
    nowMs - at <= 5 * 60_000;
}
```

`VerifiedPrincipal` and `ReplayPolicy` objects must be built by verified IAM/PIP/PAP components. Request bodies **must never self-declare** `replayPermissions`, MFA status, or policy versions; TypeScript types do not replace runtime validation.

### 8.2. Separating scope checks from requester permission checks

```ts
function validateReplayScope(
  proposed: ReplayProposal,
  policy: ReplayPolicy,
  nowMs: number,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!Number.isFinite(nowMs)) return deny("INVALID_SERVER_TIME");
  if (!policy.version ||
      !Number.isSafeInteger(policy.maxEventsPerJob) ||
      policy.maxEventsPerJob < 1 ||
      !Number.isFinite(policy.maxLifetimeMs) ||
      policy.maxLifetimeMs <= 0) {
    return deny("INVALID_REPLAY_POLICY");
  }
  if (!Number.isSafeInteger(proposed.fromSequence) ||
      !Number.isSafeInteger(proposed.toSequenceExclusive) ||
      proposed.fromSequence < 0 ||
      proposed.toSequenceExclusive <= proposed.fromSequence) {
    return deny("INVALID_EVENT_RANGE");
  }
  const count = proposed.toSequenceExclusive - proposed.fromSequence;
  if (count > policy.maxEventsPerJob) {
    return deny("REPLAY_RANGE_TOO_LARGE");
  }
  if (!Number.isFinite(proposed.notBeforeMs) ||
      !Number.isFinite(proposed.expiresAtMs) ||
      proposed.expiresAtMs <= nowMs ||
      proposed.notBeforeMs >= proposed.expiresAtMs ||
      proposed.expiresAtMs - proposed.notBeforeMs >
        policy.maxLifetimeMs) {
    return deny("INVALID_REPLAY_DURATION");
  }
  if (!proposed.reasonRef.trim()) {
    return deny("REPLAY_REASON_REQUIRED");
  }

  // Fixed allowlist; never let clients pick an arbitrary topic.
  if (proposed.sourceStream !== "invoice-events" ||
      proposed.eventType !== "invoice.approved.v1" ||
      proposed.destination !== policy.supportedInvoiceDestination) {
    return deny("EVENT_TYPE_OR_DESTINATION_FORBIDDEN");
  }
  if (proposed.mode !== "REBUILD_PROJECTION") {
    return deny("MODE_REQUIRES_DIFFERENT_POLICY");
  }
  return { effect: "PERMIT", policyVersion: policy.version };
}

function authorizeReplayRequest(
  actor: VerifiedPrincipal | null,
  proposed: ReplayProposal,
  policy: ReplayPolicy,
  nowMs: number,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor?.authenticated || !actor.active) {
    return deny("INVALID_REQUESTER");
  }
  if (!actor.replayPermissions.includes("events:replay-request")) {
    return deny("REPLAY_REQUEST_PERMISSION_MISSING");
  }
  if (!actor.activeTenantIds.includes(proposed.tenantId)) {
    return deny("TENANT_NOT_AUTHORIZED");
  }
  if (!hasRecentMfa(actor, nowMs)) return deny("FRESH_MFA_REQUIRED");
  return validateReplayScope(proposed, policy, nowMs);
}
```

**Important limitation:** Subtracting sequences only **bounds the maximum span**; it does not guarantee actual event count equals sequence span because streams can be sparse. Production needs event-count/quota/cost enforcement elsewhere. `reasonRef` does not prove a ticket is open or approved; the PIP must verify tickets and approvers before issuing jobs. The example allows `notBeforeMs` in the past if `expiresAtMs` has not passed; **jobs may run only after approval**, and the executor checks `notBefore <= now < expiresAt` again.

### 8.3. Approval differs from requesting

```ts
type ReplayJobReview = Readonly<{
  jobId: string;
  tenantId: string;
  requestedBy: string;
  state: "PENDING" | "APPROVED" | "RUNNING" |
         "COMPLETED" | "REVOKED" | "FAILED";
  proposal: ReplayProposal;
  expectedJobVersion: number;
}>;

function authorizeReplayApproval(
  reviewer: VerifiedPrincipal | null,
  job: ReplayJobReview,
  policy: ReplayPolicy,
  nowMs: number,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!reviewer?.authenticated || !reviewer.active ||
      !reviewer.replayPermissions.includes("events:replay-approve")) {
    return deny("APPROVER_PERMISSION_MISSING");
  }
  if (reviewer.id === job.requestedBy) {
    return deny("SELF_APPROVAL_FORBIDDEN");
  }
  if (!reviewer.activeTenantIds.includes(job.tenantId) ||
      job.proposal.tenantId !== job.tenantId) {
    return deny("APPROVER_TENANT_MISMATCH");
  }
  if (!hasRecentMfa(reviewer, nowMs) ||
      job.state !== "PENDING" ||
      !Number.isSafeInteger(job.expectedJobVersion) ||
      job.expectedJobVersion < 1) {
    return deny("STALE_OR_INVALID_APPROVAL");
  }
  // Re-validate current scope via pure validator.
  // Do not falsely require replay-request permission on the approver.
  const scope = validateReplayScope(job.proposal, policy, nowMs);
  if (scope.effect !== "PERMIT") {
    return deny("REPLAY_SCOPE_NO_LONGER_ALLOWED");
  }
  return { effect: "PERMIT", policyVersion: policy.version };
}
```

**Modeling note:** `validateReplayScope()` is a **pure scope check** and grants no permissions on its own. `authorizeReplayRequest()` checks requester rights, while `authorizeReplayApproval()` checks reviewer rights and SoD independently. Even when a reviewer gets Permit, the service must still cross-check tickets, current policies/memberships, quotas, and versions transactionally.

### 8.4. Quick request/approval check

```ts
const nowMs = Date.parse("2026-11-28T02:00:00Z");
const operator: VerifiedPrincipal = {
  id: "usr_binh", authenticated: true, active: true,
  activeTenantIds: ["T1"],
  mfaVerifiedAtMs: nowMs - 30_000,
  replayPermissions: ["events:replay-request"],
};
const replayPolicy: ReplayPolicy = {
  version: "replay-v4",
  maxEventsPerJob: 200,
  maxLifetimeMs: 60 * 60_000,
  supportedInvoiceDestination: "analytics-invoice-projection",
  allowExternalRedelivery: false,
};
const proposal: ReplayProposal = {
  tenantId: "T1",
  sourceStream: "invoice-events",
  eventType: "invoice.approved.v1",
  fromSequence: 1000,
  toSequenceExclusive: 1100,
  destination: "analytics-invoice-projection",
  mode: "REBUILD_PROJECTION",
  notBeforeMs: nowMs,
  expiresAtMs: nowMs + 30 * 60_000,
  reasonRef: "OPS-204",
};

authorizeReplayRequest(operator, proposal, replayPolicy, nowMs);
// PERMIT: has request permission, right tenant, valid range/mode/duration.

authorizeReplayRequest(
  operator, { ...proposal, tenantId: "T2" }, replayPolicy, nowMs
);
// DENY: TENANT_NOT_AUTHORIZED.

authorizeReplayRequest(
  operator, { ...proposal, toSequenceExclusive: 1400 },
  replayPolicy, nowMs
);
// DENY: REPLAY_RANGE_TOO_LARGE.

authorizeReplayRequest(
  operator, { ...proposal, mode: "REDELIVER_INTEGRATION" },
  replayPolicy, nowMs
);
// DENY: MODE_REQUIRES_DIFFERENT_POLICY.
```

**Do not misinterpret `PERMIT` here as the job having run.** It only permits creating the **request**; approval, execution, and consumer effects all require checks and audits at later checkpoints.

## 9. PEP at the replay worker: revalidate every job and every event

Once a job is approved, a broker may deliver a message carrying `jobId` to a worker. **Never trust** a `ReplayJob` object embedded verbatim in the queue if it could be tampered with, stale, or reused after revocation. The worker must load the authoritative version, verify actor/service identity, and **re-fetch permissions before reading or publishing events**.

### 9.1. Defining execution context

```ts
type ReplayExecutor = Readonly<{
  serviceId: string;
  authenticated: boolean;
  active: boolean;
  permittedTenants: readonly string[];
  permittedDestinations: readonly Destination[];
  permissions: readonly (
    "events:replay-execute" |
    "events:read-history" |
    "projection:rebuild"
  )[];
}>;

type CurrentReplayJob = Readonly<{
  id: string;
  proposal: ReplayProposal;
  requestedBy: string;
  approvedBy: string | null;
  state: "PENDING" | "APPROVED" | "RUNNING" |
         "COMPLETED" | "REVOKED" | "FAILED";
  version: number;
  currentPolicyVersion: string;
  maxEvents: number;
}>;

type VerifiedEventEnvelope = Readonly<{
  eventId: string;
  tenantId: string;
  sourceStream: StreamName;
  sequenceNo: number;
  eventType: EventType;
  resourceId: string;
  retentionState: "AVAILABLE" | "REDACTED" | "PURGED";
  integrityVerified: boolean;
  // System verifies event payloads per dedicated schema/version,
  // never trusting this as a command or token issued by original actor.
}>;

type ReplayExecutionContext = Readonly<{
  nowMs: number;
  policyVersion: string;
  approvalValidNow: boolean;
  dataAccessAllowedNow: boolean;
  consumerCanBuildProjectionNow: boolean;
  jobExecutionFenceValid: boolean;
}>;
```

### 9.2. Decision before the consumer receives the payload

```ts
function authorizeReplayEventExecution(
  executor: ReplayExecutor | null,
  job: CurrentReplayJob | null,
  event: VerifiedEventEnvelope | null,
  context: ReplayExecutionContext,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!executor?.authenticated || !executor.active ||
      !executor.permissions.includes("events:replay-execute") ||
      !executor.permissions.includes("events:read-history")) {
    return deny("EXECUTOR_NOT_AUTHORIZED");
  }
  if (!job || !event ||
      job.state !== "RUNNING" ||
      !Number.isSafeInteger(job.version) ||
      job.version < 1) {
    return deny("JOB_OR_EVENT_NOT_CURRENT");
  }
  const req = job.proposal;
  if (!executor.permittedTenants.includes(req.tenantId) ||
      !executor.permittedDestinations.includes(req.destination)) {
    return deny("EXECUTOR_SCOPE_MISMATCH");
  }
  if (!job.approvedBy || job.approvedBy === job.requestedBy ||
      !context.approvalValidNow ||
      !context.jobExecutionFenceValid) {
    return deny("APPROVAL_OR_EXECUTION_FENCE_INVALID");
  }
  if (!Number.isFinite(context.nowMs) ||
      context.nowMs < req.notBeforeMs ||
      context.nowMs >= req.expiresAtMs) {
    return deny("REPLAY_JOB_EXPIRED_OR_NOT_STARTED");
  }
  if (!context.policyVersion ||
      job.currentPolicyVersion !== context.policyVersion) {
    return deny("POLICY_VERSION_NOT_CURRENT");
  }
  if (!event.integrityVerified ||
      event.retentionState !== "AVAILABLE" ||
      !event.eventId || !event.resourceId) {
    return deny("UNVERIFIED_OR_RESTRICTED_EVENT");
  }
  if (event.tenantId !== req.tenantId ||
      event.sourceStream !== req.sourceStream ||
      event.eventType !== req.eventType ||
      !Number.isSafeInteger(event.sequenceNo) ||
      event.sequenceNo < req.fromSequence ||
      event.sequenceNo >= req.toSequenceExclusive) {
    return deny("EVENT_OUTSIDE_REPLAY_SCOPE");
  }
  if (req.mode !== "REBUILD_PROJECTION" ||
      !executor.permissions.includes("projection:rebuild") ||
      !context.dataAccessAllowedNow ||
      !context.consumerCanBuildProjectionNow) {
    return deny("MODE_OR_CONSUMER_PERMISSION_MISSING");
  }
  if (!Number.isSafeInteger(job.maxEvents) || job.maxEvents < 1) {
    return deny("INVALID_EXECUTION_QUOTA");
  }
  return { effect: "PERMIT", policyVersion: context.policyVersion };
}
```

This function **does not** use `event.originalActorId` to establish the executor's permissions. It verifies the replay job and event are **within scope**, current approval, timing, worker and consumer permissions, data eligibility, and policy version. Inputs like `approvalValidNow`, `integrityVerified`, or `dataAccessAllowedNow` must **be computed by authoritative systems** from protected stores/metadata—never taken as booleans from messages or request bodies.

**Limitation:** `maxEvents` is only format-checked here. Job totals, quotas, and rate counters must be enforced **at the job scheduler/DB layer with concurrency controls**, not solely by inspecting single events. For large or expensive event payloads, cap volume, rate, duration, and fan-out as well.

### 9.3. Worker pseudocode: queues carry references only

```ts
// Pseudocode, not standalone runnable: repositories/IAM/PDP must be implemented.
async function consumeReplayQueueMessage(message: {
  jobId: string;
  expectedJobVersion: number;
}) {
  const executor = await workloadIdentity.currentVerifiedService();
  const job = await replayJobs.loadCurrent(message.jobId);
  if (!job) return rejectAndAudit("UNKNOWN_REPLAY_JOB");

  // Check even before reading the archive.
  await replayJobs.claimWithAuthorizationFence({
    jobId: job.id,
    expectedVersion: message.expectedJobVersion,
    serviceId: executor.serviceId,
  });
  const runningJob = await replayJobs.loadCurrent(job.id);

  const events = eventStore.iterateVerifiedRange({
    tenantId: runningJob.proposal.tenantId,
    sourceStream: runningJob.proposal.sourceStream,
    from: runningJob.proposal.fromSequence,
    toExclusive: runningJob.proposal.toSequenceExclusive,
  });

  for await (const event of events) {
    const currentJob = await replayJobs.loadCurrent(runningJob.id);
    const currentContext = await replayPolicy.currentFor({
      executor, job: currentJob, event, nowMs: Date.now(),
    });
    const decision = authorizeReplayEventExecution(
      executor, currentJob, event, currentContext
    );
    if (decision.effect !== "PERMIT") {
      await audit.recordReplayDenial(currentJob?.id, event.eventId, decision);
      throw new Error("REPLAY_AUTHORIZATION_DENIED");
    }

    await projectionConsumer.applyIdempotently({
      event,
      tenantId: currentJob!.proposal.tenantId,
      destination: currentJob!.proposal.destination,
      replayJobId: currentJob!.id,
      expectedJobVersion: currentJob!.version,
    });
    await replayJobs.countOneProcessedWithinQuota(currentJob!.id);
  }
}
```

**Real enforcement points:** `claimWithAuthorizationFence()` must verify worker permissions before transitioning the job to `RUNNING`; `loadCurrent()`/`currentFor()` must not read stale caches when policy requires fast revocation. `countOneProcessedWithinQuota()` **after** `apply` illustrates control flow only; production must **conditionally reserve quota before side effects or combine quota+effect in one transaction** so concurrent workers or crashes cannot exceed limits. For outbound outboxes, apply job version/revocation fences per consistency contract at dispatch.

### 9.4. Never treat service credentials as business permissions

Workers often possess technical permissions to read logs across multiple tenants. Those rights must be bounded by **service IAM**, yet they are **not** business permissions to replay any tenant or event. The consumer PEP must still check:

- Is the job's destination actually allowed to receive this event type?
- Does the consumer identity have permission to write to the target projection/topic?
- Does the event belong to an allowed tenant and classification?
- Is the consumer running in a replay-safe mode?
- Are forbidden side effects like emails, payouts, role assignments, MFA resets, or looping new events prevented?

When forwarding messages to other services, retain integrity-protected provenance and authz decision references per internal standards; never trust self-declared `X-Tenant-Id` or `isAdmin=true` headers in messages.

## 10. Idempotency and side effects: replays must not double business effects

**Replay authorization and idempotency are closely related yet do not replace one another.** An authorized job can still cause harm if consumers repeat side effects, while an idempotent consumer does not mean anyone may replay events to it.

### 10.1. Separating side-effect classes

| Consumer action | Example | Safe replay default |
| --- | --- | --- |
| **Projection update** | Sum T1 invoices | May execute within approved generation/scope |
| **Audit projection** | Rebuild display history | Needs audit-read permissions; never leak PII beyond policy |
| **Notification** | Send “Invoice approved” email | Do not resend by default; needs dedicated policy and dedup |
| **Payment/payout** | Initiate bank transfer | **DENY** in projection replay; requires new command and authorization |
| **Role/security change** | Assign role, reset MFA | **DENY** in event replay; dedicated permission workflow |
| **Publish downstream** | Push event to accounting system | Mode/destination allowlists only, idempotent consumer effects |
| **External webhook** | Call third-party system | Evaluate dedicated contracts, idempotency keys, and authorization |

An `invoice.approved.v1` event **must never turn into** a new `invoice:approve` merely because it contains the word `approved`. Projection rebuilds apply **historical state transitions onto read models** only, never mutating write-model aggregates again.

### 10.2. Deduplication keys must be scoped by consumer/effect

```text
Event identity:  (sourceStream, eventId)   // or equivalent trusted identifier
Consumer:        analytics-invoice-projection
Generation:      rebuild-20261128-001
Effect:          projection-write

Idempotency key =
    consumerId + generation + tenantId + eventId + effectKind
```

When rebuilding from scratch, a **new generation** lets facts be re-applied into an **isolated/fresh projection table**. Conversely, for sending emails or transferring funds, dedup must typically span **across replays by business operation/effect identity**, never minting a new generation to accidentally re-send or re-pay.

### 10.3. Transactional apply for projections

```sql
BEGIN;

-- This statement is part of an already-verified transaction:
--   job still authorized, unrevoked, within quota, event in scope.
INSERT INTO replay_effect_ledger (
  consumer_id, projection_generation, tenant_id,
  event_id, effect_kind
)
VALUES (
  :verified_consumer_id, :verified_generation,
  :verified_event_tenant, :verified_event_id, 'projection-write'
)
ON CONFLICT DO NOTHING
RETURNING event_id;

-- If INSERT returns 1 row: conditionally apply reducer to the
-- right tenant/generation projection in the SAME transaction.
-- If INSERT returns 0 rows: effect was already recorded earlier,
-- do not apply the reducer a second time.

-- UPDATE invoice_projection
-- SET ... WHERE tenant_id=:verified_event_tenant AND generation=:gen;

COMMIT;
```

**This is a transaction pattern**, not a complete standalone SQL script: the application checks `INSERT RETURNING` and invokes the reducer only on a new insert. If the reducer fails, the transaction must roll back the ledger row too. Never commit the ledger successfully and run the reducer in a separate transaction while claiming atomicity.

### 10.4. External side effects need dedicated outboxes/idempotency

Emails, webhooks, and payment APIs sit **outside** the database transaction. Writing `processed_event=true` and then calling an external system can crash in between. Use a **transactional outbox** to mint an operation with a stable idempotency key, a retrying dispatch worker, and downstream idempotency where supported. If the external system lacks dedup, build reconciliation/approvals and never advertise system-wide “exactly once.”

For payouts, never use a replay projector to invoke payments. If compensating or retrying a failed transaction is needed, issue a **new business command** with policy authorization, reason/approval, limits, SoD, current resource state, and a business-operation idempotency key.

### 10.5. Ordering and snapshot versions

Stateful projections can require events in **aggregate/partition sequence order**, especially when `InvoiceCreated`, `InvoiceApproved`, and `InvoiceRefunded` follow one another. Uncontrolled parallel replays can reconstruct corrupt state even when every event is authorized.

Do not equate per-stream sequences with global or per-tenant sequences unless the architecture guarantees them. Choose appropriate partition/ordering keys, snapshot boundaries, and deterministic dedup/reducers. Across event schema evolutions, consumers must handle versions and migration rules rather than skipping authorization on parser errors.

**Event-type scope must match projection goals:** replaying `invoice.approved.v1` alone suits counting approvals, yet **is insufficient** to reconstruct an invoice's current state if `invoice.created`, `invoice.refunded`, or other event types exist. For full state rebuilds, use an approved template covering every required event type while preserving ordering—never widen allowlists by bypassing authorization checks.

## 11. Verifying event origin, preserving tenants, and data policies

Events arriving from a broker **are not inherently trustworthy**: a buggy producer could write the wrong tenant, events could arrive from staging, be altered on integration paths, or be published with leaked service credentials. Replays multiply those errors across consumers.

### 11.1. Producer authorization

When initially recording events:

1. Producers need an **authenticated service identity** with the broker/event store.
2. Services may publish **only designated event types/topics/tenants** per policy. Never use one service key allowed to publish all business events unless necessary.
3. Producers must record events only after the business action is **authorized and committed** via transactions/outboxes or matching consistency mechanisms.
4. Event envelopes must include ID/type/version/tenant/resource/occurredAt/trace/correlation and appropriate integrity/provenance.
5. Payloads must follow schemas, data classifications, and data minimization; never embed access tokens, passwords, or raw credentials.

**Producer authn/authz and original user authorization are separate checks.** An invoice service permitted to emit `invoice.approved` does not gain license to approve invoices for any user without enforcing business action policies.

### 11.2. How are event provenance and integrity verified?

Depending on architecture, proof can come from **write-protected event stores**, durable transaction logs/outboxes, boundary signatures/HMACs, schema registries, and server-attached provenance metadata. A `payload_digest` only detects tampering **if the expected digest is also protected from modification**; hashing a self-declared payload proves nothing about who produced it.

Sound verification steps:

- The event exists in a **trusted source**, with non-spoofed, non-colliding event IDs/sequences.
- The producer/service identity was permitted to emit that type at original creation per contract.
- Envelope tenant/resource match trusted sources, not merely client-submitted JSON.
- Event type/version are recognized by schema validators, payload is valid, and size limits hold.
- If using signatures, verifiers trust preconfigured issuers/keys, enforce rotation, and never load keys dynamically from the event itself.
- Redacted/purged data is never re-read from backups violating current retention policies.

An event lacking integrity must never reach privileged consumers. Route it to **quarantine**, record the reason, and investigate; never auto-allow records merely because they sat in a DLQ.

### 11.3. Cross-tenant isolation at both source and destination

Some systems share topics across thousands of tenants. When job `T1` is approved, never replay all events in that partition. Enforce:

```text
Job.tenantId = T1
Event.tenantId (verified) = T1
Destination.tenantId/partition = T1
Consumer authorization for T1 = PERMIT

If any component disagrees:
  DENY, do not publish and do not write projection.
```

For derived data, ensure `projection_rows.tenant_id` or partition keys come from the **verified job/event tenant**, never from attacker-modifiable `payload.tenantId`. When joining events with resources, verify exact object/tenant and current relationships per processing purpose.

### 11.4. Field-level authorization and PII in replays

Being allowed to replay event metadata does not grant access to read every field:

| Field | Example | Rule |
| --- | --- | --- |
| Public-safe metadata | Event type, sequence, status | May display per dashboard scope |
| Tenant-confidential | Invoice amount, customer name | Readers/consumers with matching data classification only |
| Sensitive field | Bank details, government ID | Mask/redact or block per data policy |
| Credential/secret | API key, password reset token | Never place in events; treat leaks as incidents |
| Audit-only | Original policy decision reference | Appropriate audit readers only |

**Payload filtering** must happen before outputting to destinations with wider read scopes. Never ship raw PII events to analytics and rely on the analytics UI to hide columns. If a consumer requires a deleted field, the replay must **fail cleanly or use a schema that no longer needs that field**—never pull originals back out of retention-violating backups.

### 11.5. Schema evolution and event type confusion

`invoice.approved.v1` and `invoice.approved.v2` can differ in structure or meaning. Consumers must not guess versions from untrusted properties and invoke dangerous handlers. A version adapter must:

- Be allowlisted for the exact type/version.
- Validate payload schemas and constrain fields.
- Never convert event facts into commands.
- Never let a new `tenantId` field override the verified tenant.
- Be tested with unknown versions, missing fields, duplicate event IDs, and oversized payloads.

Unknown types/schemas → **never execute privileged side effects**; log/quarantine per policy.

## 12. Replay lifecycle, revocation, and consistency controls

### 12.1. Job state and its difference from authorization

```mermaid
stateDiagram-v2
  [*] --> PENDING: requester creates
  PENDING --> APPROVED: independent reviewer approves
  PENDING --> REVOKED: cancelled/rejected
  APPROVED --> RUNNING: worker claims and re-verifies
  APPROVED --> REVOKED: revoked or expired
  RUNNING --> COMPLETED: scope finished
  RUNNING --> FAILED: error/permission lost
  RUNNING --> REVOKED: cancelled/revoked
  FAILED --> PENDING: new request per policy
  COMPLETED --> [*]
  REVOKED --> [*]
```

This is an **illustrative state machine**, not an implication that a `RUNNING` job holds infinite authority. Every batch/event/dispatch must check state and authorization with appropriate freshness; `expiresAt` still governs the job even when brokers are busy.

### 12.2. Who may revoke and when?

Policies can let requesters stop their own jobs, reviewers reject before execution, tenant admins revoke per tenant, and platform security urgently disable a template. All `events:replay-cancel/revoke` operations need permission checks and audits:

- **Never silently alter scope** after a job is approved. Changing tenant/type/range/destination/mode → requires a new request or reapproval.
- **Never resurrect a `REVOKED` job** by editing expiry or re-pushing queue messages.
- **Never assume cancellation rolls back committed side effects.** Projection rebuilds can drop unpublished generations; sent emails or webhooks cannot be “unsent.”
- **Never delete audit trails** to make a job appear as if it never ran.

### 12.3. Revocation while the worker is processing: TOCTOU

```text
t1: Worker loads ACTIVE/RUNNING job and receives PERMIT.
t2: Security admin revokes job, worker role, or destination permission.
t3: Worker still holds stale snapshot and writes projection/dispatches event.

If contract states revocation takes effect before t3,
commit at t3 must not rely on the old PERMIT.
```

Defense layers:

1. **Job version/authorization fence:** state updates bump version; workers check before commit.
2. **Transactions/locks or compare-and-set:** write side effects only while job/tenant/destination conditions remain valid at use time.
3. **Grant/role/policy epochs:** catch changes to worker rights or dependent scopes.
4. **Short, managed leases:** workers hold scoped execution rights for short windows; leases need explicit revocation contracts.
5. **Outbox dispatch gate:** if external dispatch has not occurred yet, recheck when the dispatcher pulls from the outbox.

No single `if (job.state==="RUNNING")` check at the top of a function can protect a multi-minute run. **Consistency choices** match risk: internal projection rebuilds may tolerate slightly more lag than payouts or emails; never claim “immediate revocation” when architecture only polls hourly.

### 12.4. Quotas and rate limiting are part of replay authorization

Permission to replay one event does not authorize replaying **a million times**. Policies can enforce:

| Limit | Illustrative example | Why |
| --- | --- | --- |
| Max range/event count | Max 200 events/job | Prevents broad data reads/DoS |
| Time window | Job expires after 60 minutes | Prevents indefinite grants |
| Concurrent jobs | One active job/tenant/type | Reduces races and ordering bugs |
| Destination quota | Single analytics projection only | Prevents fan-out/exfiltration |
| Max payload bytes | 1 MiB/event per schema | Blocks oversized messages |
| Rate | 50 events/sec illustrative | Caps downstream load |
| Data classification | Bans restricted from analytics | Limits data leakage |

Numbers are illustrative; real limits depend on architecture and risk. Quotas must be enforced via transactions/atomic counters or sound concurrency controls—**never just incrementing a local variable after processing**. On crash retries, distinguish **attempt counts**, **unique events processed**, and **effects committed**.

### 12.5. Caches and stale decisions

A cached `PERMIT` for `T1/invoice-events → analytics` must never be reused for:

- Tenant T2, or another source or event type.
- Destination `external-accounting`.
- Mode `REDELIVER_INTEGRATION` instead of `REBUILD_PROJECTION`.
- Old job versions after scope changes or revocations.
- A new consumer/service identity lacking permission.
- New event classifications/policy versions requiring data masking.

Decision caches should key on `executorId, jobId/version, tenant, type, mode, destination, event metadata/classification, policy/grant epochs, expiresAt` with invalidation honoring the contract. When PIP/PDP fail or caches cannot verify current state, **fail closed** on sensitive side effects.

### 12.6. Dry-run and staging environments are not automatically safe

A “Dry run” button must **genuinely produce zero side effects**. Never simply put `dryRun=true` in the UI while letting production consumers run normally. Use isolated dry-run handlers/pipelines lacking write credentials for payments/notifications, never publish to production targets, and verify mode at the PEP/consumer.

Production events copied to staging may contain real data; test replays still require tenant/data access policies, redaction, and isolated environments. A staging service token must never be accepted to publish to a production broker.

## 13. Auditing replays: who did what, on which data, with what outcome?

### 13.1. Audits must never blur original actor and replay actor

An illustrative audit event:

```json
{
  "event": "messaging.replay_event_decision",
  "requestId": "req_910",
  "replayJobId": "rpl_001",
  "requestedBy": "usr_binh",
  "approvedBy": "usr_an",
  "executedByService": "svc_replay_worker",
  "originalActorId": "usr_lan",
  "tenantId": "T1",
  "sourceStream": "invoice-events",
  "sourceEventId": "evt_00042",
  "sourceSequence": 1050,
  "eventType": "invoice.approved.v1",
  "destination": "analytics-invoice-projection",
  "mode": "REBUILD_PROJECTION",
  "originalEventOccurredAt": "2026-11-20T02:00:00Z",
  "replayEvaluatedAt": "2026-11-28T02:01:00Z",
  "policyVersion": "replay-v4",
  "decision": "PERMIT",
  "enforcement": "PROJECTION_WRITE_COMMITTED",
  "effectKey": "analytics:T1:rebuild-001:evt_00042"
}
```

**Do not log raw event payloads containing PII/secrets, session cookies, access tokens, signing keys, or bank data.** To debug invalid events, log metadata and safe checksums/references; only separately authorized users may inspect payloads per policy.

### 13.2. Track both decisions and real effects

Steps should produce distinct events or clear outcome fields:

- Job requested/approved/rejected/revoked, by whom and when.
- Worker claims, starts execution, policy/version transitions, pauses/finishes.
- Each event passes integrity/tenant/type/range/data-policy verification and gets PERMIT/DENY.
- Whether the event applied to the projection or was deduped/quarantined.
- Whether external side effects dispatched or failed/retried.
- Job finishes with totals for **unique processed**, **duplicates skipped**, **denied**, **quarantined**, and **errors**.

An event with `decision=PERMIT` whose DB transaction rolled back must never log `enforcement=COMMITTED`. Conversely, never claim “replay DENIED, zero side effects” if an email went out before an audit failure occurred.

### 13.3. Audits and alerts for anomalous behavior

Monitor signals such as:

1. Repeated replays of the same events/range immediately after job failures.
2. Operators frequently requesting wide ranges, sensitive data, or multiple tenants.
3. Destinations shifting from internal projections to external accounting.
4. Matching requester and approver, or bypassed approvals.
5. Workers using unfamiliar service credentials or publishing to unapproved topics.
6. Spikes in side effects: duplicate emails, webhooks, or payouts.
7. Events failing tenant/sequence/type, schema validation, or integrity checks.
8. Revoked replay grants/jobs where consumers keep processing.

Monitoring cannot replace PEPs: incidents must be **blocked at decisions and transactions**, not caught only after alerts fire.

## 14. Replay authorization testing matrix

Tests must cover **replay requests**, **approvals**, **worker execution**, **per-event authorization**, **consumer effects**, and **committed data**. An API returning `403` after a worker already emitted events to an unauthorized topic **is still a security bug**.

| Test case | Condition | Expected |
| --- | --- | --- |
| Valid request | T1 operator requests small invoice type/range, analytics target | **PERMIT to create request**, does not auto-run |
| Unauthenticated operator | Submits replay request without credentials | **DENY**, no job created |
| Inactive operator | Account locked | **DENY** |
| Operator lacks request permission | Holds dashboard read only | **DENY** |
| Wrong-tenant operator | Belongs to T1 only, requests T2 replay | **DENY** |
| Disallowed source stream | Requests `identity-events` instead of invoice | **DENY** per allowlist |
| Wrong event type requested | Requests `member.role-changed.v1` | **DENY** per sample policy |
| Empty range requested | `fromSequence == toSequenceExclusive` | Validation error |
| Inverted range requested | `fromSequence > toSequenceExclusive` | Validation error |
| Negative/non-integer range | Negative, fractional, NaN sequence | Validation error |
| Range too wide | 400 sequences when max is 200 | **DENY** |
| Expiry too long | Job lifetime exceeds policy | **DENY** |
| Job expired | `now >= expiresAt` | **DENY**, do not continue |
| Stale MFA | Replay action requires fresh MFA | **DENY/STEP-UP** |
| Missing reason/ticket | No valid justification | **DENY** |
| Self-declared ticket ID only | Ticket closed or belongs to wrong tenant | **DENY** after PIP verify |
| Requester self-approves | `requestedBy == approvedBy` | **DENY** per SoD |
| Reviewer lacks permission | Holds history-read role without approval right | **DENY** |
| Reviewer in wrong tenant | T2 approver approves T1 job | **DENY** |
| Approval revoked | Job still APPROVED while ticket/approval revoked | **DENY** when worker runs |
| Job modified after approval | Destination/mode/range edited | Blocked, needs reapproval/new job |
| Stale job version | Two reviewers/workers update old version | Only valid CAS commits |
| PENDING job reaches worker | Queue delivers unapproved job | **DENY** |
| Unauthenticated worker | Invalid service identity | **DENY**, never reads payloads |
| Worker lacks execute permission | Holds `events:read-history` only | **DENY** |
| Worker permitted for T1 only | T2 job/stream | **DENY** |
| Destination outside allowlist | Swaps analytics for `payment-command-topic` | **DENY** |
| Mode changed to integration | `REDELIVER_INTEGRATION` ungranted by sample policy | **DENY** |
| DRY_RUN triggers side effects | Consumer sends email on dry run | Test catches and blocks |
| Fake/non-existent event ID | Envelope not from trusted event store | **DENY/quarantine** |
| Invalid event integrity | Digest/signature/provenance mismatch | **DENY/quarantine** |
| Producer lacked permission | Producer unauthorized for event type | Blocked at source or quarantined on detection |
| Wrong-tenant event inside range | T1 job, T2 event | **DENY**, do not write projection |
| Wrong-resource event | Resource/tenant mapping mismatch | **DENY/quarantine** |
| Out-of-range sequence event | Job `[1000,1100)`, event sequence 1100 | **DENY** |
| Wrong type/stream event | Invoice job receives identity event | **DENY** |
| Unknown event schema | Version/type unsupported by parser | **DENY/quarantine** |
| Oversized event payload | Exceeds size limit | Not processed; zero side effects |
| REDACTED event | PII fields stripped | Never fetches originals against retention policy |
| PURGED event | Data legitimately erased | Never resurrected from backups |
| Original actor's role revoked | Valid historical event, t2 actor lost rights | Projection rebuild may pass; **never re-run command** |
| Original actor no longer exists | Event remains integrity-verified fact | Never forge actor session; audit retains provenance |
| Fake original decision | Payload self-declares `originalDecision=PERMIT` | Never trusted as access token |
| Current policy bans PII in projection | Event holds sensitive data | Filter/mask or **DENY** |
| Worker permission revoked | Job is RUNNING | Blocks next effects per revocation contract |
| Job revoked between check and commit | TOCTOU | Version/fence/transaction stops unauthorized commit |
| Policy version mismatch | Job under looser old policy | **DENY/re-review** |
| T1 cached permit reused for T2 | Cache key missing tenant | Zero data leaks or false accepts |
| Cached permit reused for different mode | Rebuild permit reused for redelivery | **DENY** |
| Replay source swapped | Queue job ID points to different source | Worker loads current job and blocks |
| Duplicate delivery | Broker delivers same event ID twice | Projection effect applied once per generation |
| Repeat rebuild in new generation | Permitted new rebuild on shadow projection | Rebuilds cleanly without external side effects |
| Duplicate email | Event replayed to notifier | Never sent twice without dedicated rights/reissue |
| Duplicate payment | Event replayed into payout logic | Never creates new payout |
| Ledger written before reducer error | Transaction rolls back | Retryable; never falsely marks applied |
| Worker crashes after external call | External response unknown | Idempotency/outbox/reconciliation; no uncontrolled doubles |
| Two workers process same event | Concurrent replay in same generation | Atomic dedupe/lock keeps one effect |
| Reversed event order | Refund arrives before approval | Projection handles order/logic cleanly without corruption |
| Quota exceeded under concurrency | Two workers share maxEvents | Atomic reservations/limits stop over-processing |
| Fake queue `authorized=true` | Payload self-declares permit | Never used as authorization |
| Platform admin bypass account | Calls replayer directly with broad role | Still requires action/scope/approval and audit |
| Legacy replay API or GraphQL | Entry point lacks PDP | Integration test detects/blocks |
| DLQ redriven to new target | Unapproved destination | **DENY** |
| Worker replays across environments | Staging credential writes to production | **DENY** per environment/issuer/service IAM |
| Cannot load job/PIP | Dependency timeout | **Fail closed**, never processes events |
| Mandatory audit fails to write | Effect not yet committed | Block or transaction/outbox guarantees audit |
| Audit misattributes actor | Log records only original actor Lan | Test requires separate requester/reviewer/executor |
| Dashboard response data | Operator has request right, not read payload | Masks payload / exposes zero PII |

**Unit tests** check request/approval/execution PDPs, event scope, time bounds, schemas, and dedupe keys. **Integration tests** traverse broker/event store, worker identity, job store, PIP/PDP, repositories, transactions/outboxes, consumers, and audits. Crucially, test **after DENY**: projections remain unchanged, zero emails/webhooks/payouts fire, and no cross-tenant data is read or emitted.

### 14.1. Multi-tenant test dataset

Create an event stream:

```text
sequence 1000: T1 invoice.approved INV-42 (verified)
sequence 1001: T2 invoice.approved INV-99 (verified)
sequence 1002: T1 invoice.refunded INV-42 (verified)
sequence 1003: T1 invoice.approved INV-43 (REDACTED / restricted)
```

For a T1 job permitted only `invoice.approved.v1` in `[1000,1004)`, it must never process T2's event, the distinct `refunded` event type, or the redacted event where current policy disallows reading raw payloads. **Note:** `REDACTED` in the fixture indicates storage state, not a real event type.

### 14.2. Verifying outcomes with databases and external spies

A thorough test asserts:

```ts
// Pseudocode test runner; helpers implemented by project.
const beforeT2 = await readProjectionRows("T2");
const paymentCallsBefore = paymentGatewaySpy.callCount();
const emailCallsBefore = emailSenderSpy.callCount();

await executeApprovedReplayJob({
  jobId: "rpl_T1_projection",
  requestedTenantId: "T1",
});
await executeApprovedReplayJob({
  jobId: "rpl_T1_projection",
  requestedTenantId: "T1",
}); // Retry same generation.

expect(await readProjectionRows("T2")).toEqual(beforeT2);
expect(paymentGatewaySpy.callCount()).toBe(paymentCallsBefore);
expect(emailSenderSpy.callCount()).toBe(emailCallsBefore);
expect(await countEffectsForEvent(
  "analytics-invoice-projection", "T1", "evt_00042",
  "projection-write", "rebuild-001"
)).toBe(1);
```

**Never assert HTTP status alone.** A worker can return an error after already sending an email; inspecting DBs, queues, outboxes, and external spies catches unauthorized side effects. With brokers, test duplicate delivery, reordering, mid-batch cancel/revoke, and consumer crashes across transaction boundaries.

### 14.3. Time boundaries

If a replay job has `notBefore=09:00`, `expiresAt=10:00`:

| Evaluation time | Time condition |
| --- | --- |
| 08:59:59.999 | **DENY** |
| 09:00:00.000 | Eligible for time condition |
| 09:59:59.999 | Eligible, but commit must be guarded |
| 10:00:00.000 | **DENY** |
| 10:00:00.001 | **DENY** |

Use UTC instants and server clocks; never trust `now` from job payloads. For long side-effecting operations, define effective timestamps and suitable commit/lease mechanisms. Never let a job finish after expiry merely because it started earlier, unless policy explicitly grants a dedicated approved execution window.

## 15. Case study

System setup:

- Company A's tenant `T1` and Company B's tenant `T2`.
- At t0, Lan is `invoice_approver` in T1, approves `INV-42`, and `evt_42 / invoice.approved.v1` is validly recorded in the event store.
- At t1, Lan loses the approver role. T1 later records `invoice.refunded.v1` events.
- At t2, Binh has permission to request T1 projection rebuilds, and An has replay approval permission and is distinct from Binh.
- The proposed job reads `invoice-events` sequences `[1000,1100)`, only `invoice.approved.v1` belonging to T1, writing to `analytics-invoice-projection`, max 100 events, expiring in 30 minutes.
- Worker `svc_replay_worker` has permission to read T1's event archive and write to that exact projection; it lacks permission to initiate payouts.

**Questions:**

1. Having requested the replay as above, can Binh run it immediately just because he holds `events:replay-request`?
2. Does Lan losing the approver role at t1 force `evt_42` to be skipped during projection rebuild?
3. The job selects `[1000,1100)` yet the stream interleaves T2 events; may all events in the range be processed?
4. What if Binh changes destination to `payment-command-topic` while keeping the old approval?
5. May the worker authorized to rebuild the projection call `ApproveInvoice` or re-send confirmation emails?
6. The broker delivers `evt_42` three times in the same generation; how many projection effects should occur?
7. A security admin revokes the job mid-batch while the worker holds a cached `PERMIT`; may it continue?
8. A historical event is marked `REDACTED` due to personal data; may raw backups be accessed to rebuild the projection?

**Answers:**

1. **No.** `events:replay-request` only permits creating the request. The job needs SoD/policy approval, and the worker must re-verify at execution.
2. **Not automatically skipped.** `evt_42` is a historical fact if provenance/integrity and retention are valid. Rebuilding projections does not require Lan to hold the approver role today; however, **never re-run the approve command** as Lan.
3. **No.** Per-event PEPs must verify `tenantId=T1` and approved source type/range; T2 events must be skipped/blocked without leaking payloads.
4. **DENY** or require new approval. Destination/mode are part of the approved scope; changing them invalidates the old approval.
5. **No.** Rebuild mode permits projection writes only; emails/payouts/commands are separate side effects blocked by default and requiring dedicated workflows, permissions, and dedup.
6. **One effect within the same generation.** Use a ledger/idempotency key bound to consumer + tenant + event + effect + generation in the same transaction as the reducer.
7. **Must not continue against the revocation contract.** The worker must re-verify job/version/permissions at appropriate checkpoints and block subsequent effects or dispatches once the grant is gone.
8. **No.** Current retention/redaction policies must be respected. If the projection cannot be built without missing fields, handle missing data/quarantine per policy; never recover PII from backups against policy.

### Design practice

Diagram two separate flows: **(A) rebuilding a read model from committed events** and **(B) retrying a failed command**. For each flow, document:

- Actor/requester/approver/executor, service identities, and policy ownership.
- PEP checkpoints before reading events, before consumers, and before side effects.
- Authoritative data sources: event provenance, tenant, resource, policy/approval, event schema, retention.
- Idempotency keys, transactions/outboxes, and duplicate/reordering handling.
- Behavior on mid-run revocation, policy changes, PIP timeouts, or job expiration.

If both flows share a path allowing `invoice.approved` to automatically invoke `ApproveInvoice` without a fresh decision, the design carries a severe risk.

## 16. Key takeaways

- **Replay is not command retry.** Historical events are **facts**; permission to use them for rebuilding projections is not permission to **re-execute business actions**.
- **Separate original actor, producer, requester, reviewer, executor, and consumer.** Each has distinct identity, action, tenant, scope, and policy; `originalActorId` in an event is not an access credential.
- **Authorize at multiple checkpoints:** when creating/approving jobs, when workers read sources, as each event is processed, and before consumers produce side effects. Never use queue `authorized=true` flags to skip PEPs.
- **Scope is an invariant:** tenant, stream, event type, sequence/time range, destination, mode, TTL, quotas, and data classification must all be checked against integrity-protected sources.
- **Historical rights differ from current rights.** Revoking an original role does not erase valid committed facts, yet today's job/worker/consumer must hold current permissions; redacted/purged data must never be restored against policy.
- **Idempotency is an essential operational control, not a substitute for authorization.** Events can arrive multiple times; dedupe by consumer/effect/generation and use transactions/outboxes for side effects.
- **Revocation, TOCTOU, caching, policy versions, and concurrency** determine whether execution permissions still hold at commit; whenever conditions cannot be verified, **deny by default / fail closed**.
- **Audits must separate decisions from actual side effects**, tracing requester, approver, executor, original actor, tenant/event/destination, and processing results; test both out-of-scope data and unwanted emails/payments/webhooks.

**Conclusion:** A safe replay does not merely ask “does this event exist?”—it proves **who is requesting**, **which data may be re-read**, **which systems may receive it**, **which side effects are allowed**, and **whether permissions remain valid at use time**. Only when every boundary is verified does replay safely serve recovery and operations without becoming an authorization bypass.
