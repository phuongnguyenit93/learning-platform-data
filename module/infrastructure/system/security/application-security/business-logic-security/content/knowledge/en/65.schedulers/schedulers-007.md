# Scheduled action audit

## 1. Objectives and scope

In the **Schedulers** chapter, scheduled action auditing is the recording of evidence to explain how an action was scheduled, authorized, blocked, or produced an effect. Evidence must link the schedule configuration, responsible principal, each run period, and the business outcome.

A single line reading `job completed successfully` is insufficient. It might merely mean the worker returned from a function while no target object changed, part of a batch failed, or an external outcome remains unknown.

After this lesson, learners can:

- Design audit events with business meaning, trusted sources, and stable linking identifiers.
- Distinguish schedules, run periods, attempts, operations, and committed effects.
- Record audits in the same transaction as local mutations and forward events to centralized storage without losing linkage.
- Trace permissions, approvals, versions, and reasons for skipping or denying actions.
- Protect audit data from unauthorized modification/deletion, information disclosure, and content spoofing.
- Test lost responses, retries, audit-write failures, contention, and permission changes while tasks are running.

The event names, schemas, and states in this lesson are an illustrative design. They must align with the actual business model and operational contracts.

## 2. What questions must auditing answer?

For a scheduled action, investigators typically need to know:

1. Who created the schedule, who edited its configuration, and who authorized this action?
2. Which tenant does the action belong to, which object does it target, and which rule version did it use?
3. When was the action supposed to run, when was it actually decided, and why was it delayed?
4. Which technical permissions did the worker run with, and where did the business authority come from?
5. How were permissions, approvals, versions, and object state verified?
6. Did any data mutation actually commit, or was there only an attempt?
7. On retry or replay, did the system create a new effect or recognize the existing operation?
8. Is there any evidence that has not yet reached centralized storage or still needs reconciliation?

OWASP recommends recording sufficient details about time, origin, principal, and action, while distinguishing event time from recording time where needed. This serves as a reference basis for building scheduler audit schemas. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Auditing does not replace preventive controls. Logging an unauthorized inventory release does not make that action valid. The backend must still enforce object-level permissions, state machines, transactions, and idempotency.

## 3. Running scenario: releasing expired inventory holds

Suppose tenant `T-17` has schedule `SCH-EXPIRE-17` checking expired inventory holds. Object `RES-41` currently holds 2 units of `SKU-771`:

```text
Reservation: RES-41
Tenant: T-17
Status: HELD
Quantity: 2
Hold generation: 3
Expiry version: 4
Expires at: 2026-11-22T08:00:00Z
Row version before change: 12
```

The permitted action is transitioning `HELD → EXPIRED` and returning the held quantity to available stock. Invariants for this example:

- Only release holds still in `HELD` status and past due.
- Never release holds already finalized into a purchase transaction.
- The same hold generation may be released at most once.
- The schedule, reservation, and inventory record tenants must match policy.
- Reservation updates, inventory updates, operations, and audit events commit together.

Purchase finalization and expiration flows must coordinate through the same checking/locking mechanism so a hold is not consumed and released simultaneously.

If payment or purchase finalization also involves external systems, local state alone does not prove external effects are synchronized. Separate late-result ingestion and reconciliation policies are needed; this lesson focuses on release decisions inside the local database.

Behaviors to detect via auditing include altering expiration to release early, swapping tenant scope, re-running to return stock twice, using stale owner permissions, or abusing manual replay to bypass checks.

## 4. Distinguishing diagnostic logs, audits, metrics, and traces

| Data type | Primary purpose | Example |
| --- | --- | --- |
| Diagnostic logs | Identify root causes of technical errors. | Stack trace when a database connection fails. |
| Audit events | Explain decisions and effects tied to principals, permissions, and objects. | Who authorized changing hold expiration; which operation released 2 units. |
| Metrics | Track aggregate counts, rates, and latencies. | Number of reservations released per minute. |
| Traces | Track paths across components. | Scheduler → queue → worker → database. |

These data types can be linked via correlation IDs, but none should be treated as a full replacement for another:

- Metrics report 100 effects occurred, usually without explaining who each effect belonged to.
- Traces may be sampled or have short retention, so they are not implicitly complete audit records.
- Error logs can be truncated, reformatted, or lack business identifiers.
- Audit events do not need full stack traces or raw payloads to be valuable.

In this example, core audit records are stored durably and not sampled away like diagnostic traces. High-volume repetitive cases need an explicit aggregation policy; mandatory evidence must never be silently dropped.

## 5. Identifiers that must be linkable

### 5.1. Each identifier has one role

| Identifier | Role |
| --- | --- |
| `scheduleId` | Schedule definition, frequency, scope, and policy. |
| `scheduleRevision` | Configuration version used to decide the action. |
| `occurrenceId` / `occurrenceKey` | Logical period or work item generated from the schedule. |
| `attemptId` | One worker try to process an occurrence. |
| `operationId` | A stably identified business effect. |
| `eventId` | An immutable audit event. |
| `correlationId` | Links processing flows across multiple components. |
| `causationId` | Links to the direct event/command that led to the current event. |

Do not use `traceId` or current timestamp as the unique key for a business effect. Retries can generate new traces while still pointing to the same operation.

### 5.2. Run periods and effects in the example

Intended work can be identified by:

```text
occurrenceKey = RES-41:HOLD_GENERATION-3:EXPIRY_REVISION-4
effectKey     = RELEASE_HOLD:RES-41:HOLD_GENERATION-3
```

The two keys serve two distinct purposes:

- If expiration is extended, the expiry version increments and stale notifications must not release under the old expiration.
- Regardless of multiple schedules or replays, the same hold generation can have at most one release effect.

In this design, changing scheduler frequency or incrementing `scheduleRevision` must not automatically grant new authority to release the same hold generation. The operation's unique constraint must reflect the business invariant, not just how many times the scheduler woke a worker.

For daily recurring tasks, record time zone, business period, and scheduled time in appropriate UTC form. A cron string alone cannot explain skipped periods, repeated local hours, or catch-up runs.

## 6. Events to record across the lifecycle

Logging only "started" and "finished" usually omits the most critical part: who changed the basis authorizing the action.

| Event group | What needs to be explained |
| --- | --- |
| Schedule creation | Creator, tenant, action type, scope, and permission model. |
| Schedule modification | Meaning-affecting fields changed, before/after revisions, and reason. |
| Approval/activation | Authorizer, approved content, expiration, and policy. |
| Ownership transfer/revocation | Before/after owner, ownership version, and impact on pending runs. |
| Pause/resume/cancel | Who requested, effective scope, and policy for handling emitted work. |
| Occurrence creation | Logical period, due time, config version, and target objects. |
| Execution decision | Allowed, blocked, no longer needed, or already processed earlier. |
| Effect applied | Operation, before/after states, and meaningful changes. |
| Manual retry/replay | Requesting principal, reason, work source, and related operation. |
| Reconciliation/supplementary result | What became known later after an unknown outcome. |

For batches, a summary event can record expected, applied, skipped, blocked, and failed counts. If individual effects on individual objects must be explainable, corresponding events or linkable detail records are needed. A line reading "batch succeeded: 1000" does not indicate whether object 731 was processed properly.

Do not record `effect_applied` merely because work was pushed to a queue. Enqueuing, worker claiming, validity checks, committing, and external effects are distinct milestones.

## 7. Event schemas with business meaning

The example below represents a release effect recorded alongside the business transaction:

```json
{
  "eventId": "EVT-5045",
  "eventSchemaVersion": 1,
  "eventType": "scheduler.effect_applied",
  "tenantId": "T-17",
  "scheduleId": "SCH-EXPIRE-17",
  "scheduleRevision": 6,
  "ownershipEpoch": 2,
  "occurrenceId": "OCC-301",
  "occurrenceKey": "RES-41:HOLD_GENERATION-3:EXPIRY_REVISION-4",
  "attemptId": "ATT-901",
  "operationId": "OP-61",
  "aggregateSequence": 2,
  "initiator": {
    "kind": "SYSTEM_TIMER",
    "serviceId": "scheduler-service"
  },
  "authority": {
    "mode": "BOUNDED_SERVICE_GRANT",
    "principalId": "inventory-expiry-service",
    "grantId": "GRANT-17-EXPIRE",
    "policyVersion": "inventory-expiry-policy-5"
  },
  "executor": {
    "serviceId": "inventory-worker",
    "instanceId": "worker-3",
    "leaseGeneration": 9
  },
  "target": {
    "type": "INVENTORY_RESERVATION",
    "id": "RES-41",
    "holdGeneration": 3,
    "expiryRevision": 4
  },
  "decision": "ALLOWED",
  "outcome": "APPLIED",
  "reasonCode": "HOLD_EXPIRED_AND_RELEASED",
  "before": {
    "state": "HELD",
    "rowVersion": 12
  },
  "after": {
    "state": "EXPIRED",
    "rowVersion": 13
  },
  "effect": {
    "releasedQuantity": 2,
    "skuId": "SKU-771"
  },
  "scheduledFor": "2026-11-22T08:00:00Z",
  "decisionAt": "2026-11-22T08:01:02Z",
  "recordedAt": "2026-11-22T08:01:02Z",
  "correlationId": "CORR-772",
  "causationId": "EVT-5044"
}
```

Key rules:

- `initiator` states what triggered it, `authority` states the permission basis, and `executor` states the running component. Never collapse all three into `user=system`.
- Identities, tenant, and check outcomes come from trusted server context. Clients must not self-declare approvers or `ALLOWED` results.
- `before` and `after` are allowlisted fields for explanation, not full copies of the entire object.
- `recordedAt` generated before the transaction finishes is not the exact commit instant. Only use the name `committedAt` if the data source genuinely provides those semantics.
- `aggregateSequence` in the example belongs to the occurrence stream and is assigned when locking the occurrence. It is not a global order across all events in the system.

If no effect occurred, do not populate after-states or released quantities as if executed. For example, `outcome=SKIPPED`, `reasonCode=HOLD_ALREADY_CONFIRMED` describes a completely different decision from `APPLIED`.

## 8. Classifying outcomes to prevent wrong conclusions

An illustrative set of outcomes:

| Outcome | Meaning | New effect? |
| --- | --- | --- |
| `APPLIED` | Local business mutation committed alongside the event. | Yes. |
| `SKIPPED` | Business conditions indicated execution was unnecessary or not yet eligible. | No. |
| `BLOCKED` | Permissions, approvals, or control state did not permit execution. | No. |
| `SUPERSEDED` | Proposal/work was based on a superseded version. | No. |
| `DUPLICATE_OBSERVED` | Recognized an already-existing operation. | No; points to existing effect. |
| `FAILED_BEFORE_COMMIT` | Attempt failed prior to its corresponding commit. | No committed local effect from that attempt. |
| `OUTCOME_UNKNOWN` | Effect in another component has not been determined. | Cannot conclude yet. |

Reason codes should be stable and sufficiently specific, such as `AUTHORITY_REVOKED`, `SCHEDULE_PAUSED`, `HOLD_NOT_DUE`, `EXPIRY_REVISION_CHANGED`, or `HOLD_ALREADY_CONFIRMED`. Human-readable messages may vary by language, whereas reason codes serve querying and analysis.

Never infer "no event in centralized storage" as "no effect occurred." Events might not have been delivered yet, might have failed collection, or might be outside permission filters. Reconcile against the authoritative source.

If an action calls an external party, distinguish:

```text
operation accepted locally
        -> dispatch attempted
        -> external outcome unknown / confirmed success / confirmed failure
```

A timeout is insufficient to record a final failure. Subsequent reconciliation results must be new events linked to the operation; do not rewrite history to pretend the system knew the outcome from the start.

## 9. Writing audits atomically with local effects

### 9.1. Why logging separately before or after leaves gaps

Both approaches easily create false evidence:

```text
Approach A: log "released" -> update inventory -> transaction rolls back
Result: evidence claims an effect occurred while data never committed.

Approach B: commit inventory -> call audit system -> audit connection fails
Result: effect occurred without durable evidence on that write path.
```

In this example, the audit event resides in the same transaction as the reservation, inventory, and operation. Transaction atomicity ensures changes succeed or fail together per database mechanisms. [PostgreSQL Transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html).

There is no need to call the centralized audit store while holding business locks in a transaction. Store the event locally and in an outbox inside the transaction; forward externally after commit.

### 9.2. Java pseudocode

The snippet below illustrates the action-application gate. The occurrence and attempt details have already been registered via a reliable path. Repositories, checkers, and event classes are illustrative interfaces, not standalone runnable programs.

```java
ExpiryResult applyExpiry(ExecutionContext context) {
    return transactions.required(() -> {
        Schedule schedule = schedules.lockById(context.scheduleId());
        Occurrence occurrence = occurrences.lockById(context.occurrenceId());

        relations.requireOccurrenceBelongsToSchedule(occurrence, schedule);
        workerPolicy.requireAllowed(context.worker(), schedule);

        GateDecision gate = authorityGate.evaluateCurrent(schedule, occurrence);
        if (!gate.allowed()) {
            AuditEvent event = audit.appendDecision(
                occurrence, context, gate.outcome(), gate.reasonCode());
            auditOutbox.append(event.id());
            return ExpiryResult.noEffect(gate.reasonCode());
        }

        Reservation hold = reservations.lockByTenantAndId(
            schedule.tenantId(), occurrence.reservationId());
        relations.requireSameTenant(schedule, occurrence, hold);

        Optional<Operation> existing = operations.findReleaseForGeneration(
            hold.tenantId(), hold.id(), occurrence.holdGeneration());
        if (existing.isPresent()) {
            AuditEvent event = audit.appendDuplicateObserved(
                occurrence, context, existing.get().id());
            auditOutbox.append(event.id());
            return ExpiryResult.existing(existing.get().id());
        }

        Inventory inventory = inventories.lockForReservation(hold);
        Instant decisionTime = clock.instant();
        ExpiryDecision decision = expiryRules.evaluate(
            schedule, occurrence, hold, inventory, decisionTime);

        if (!decision.allowed()) {
            AuditEvent event = audit.appendDecision(
                occurrence, context, decision.outcome(), decision.reasonCode());
            auditOutbox.append(event.id());
            return ExpiryResult.noEffect(decision.reasonCode());
        }

        HoldEvidence before = HoldEvidence.allowedFields(hold);
        Operation operation = operations.insertUniqueRelease(hold, occurrence);

        reservations.markExpired(hold);
        inventories.releaseHeldQuantity(inventory, hold.quantity());
        occurrences.markEffectApplied(occurrence, operation.id());

        AuditEvent event = audit.appendEffectApplied(
            schedule, occurrence, context, operation,
            before, HoldEvidence.allowedFields(hold), decisionTime);
        auditOutbox.append(event.id());
        businessOutbox.appendHoldReleased(operation.id(), hold);

        return ExpiryResult.applied(operation.id());
    });
}
```

Requirements to uphold when implementing:

1. All purchase finalization, extension, release, and related admin flows must use a consistent lock order or equivalent version-checking mechanism. Locking only the occurrence does not protect reservation state against purchase finalization flows.
2. `expiryRules` must verify `HELD` status, generation, expiry version, due timestamp, required permissions/versions, and inventory invariants. Writing audit logs does not replace these checks.
3. Operations have a unique constraint on the business effect key. On contention conflicts, handle appropriately after rollback and accept an existing operation only if it corresponds to the exact effect.
4. Audit, outbox, and business mutations commit together. Failure to record mandatory evidence fails the transaction per the example's policy.
5. Non-effect decision branches return normally so the decision event commits. Never write `BLOCKED` and then throw an exception causing that very record to roll back while thinking it was saved.
6. Return commit results or acknowledge messages only after the transaction completes successfully.

For unexpected exceptions causing rollback, a post-rollback error path or independent observer is needed. That path records accurately what is known without emitting `effect_applied`. If the database has not confirmed commit outcome due to a lost connection, first query by operation/idempotency key rather than assuming failure.

## 10. Forwarding events to centralized storage and handling duplicates

```mermaid
sequenceDiagram
    participant W as Worker
    participant DB as Business DB
    participant P as Outbox publisher
    participant A as Audit store

    W->>DB: Transaction: effect + operation + audit + outbox
    DB-->>W: Commit succeeded
    P->>DB: Read unsent events
    P->>A: Send eventId and immutable content
    A->>A: Verify source and deduplicate eventId
    A-->>P: Durably stored
    P->>DB: Record successful delivery
```

If the publisher finishes sending and loses the response, it may resend. The receiving store must recognize the same `eventId` rather than counting every delivery as a new effect.

A sound policy is:

- Same `eventId`, same content: recognize as redelivery.
- Same `eventId`, different content: raise a conflict alert; never upsert to silently overwrite.
- Different events sharing `operationId`: interpret by event type; do not sum all of them into effect counts.

Effect counts can rely on applied operations or deduplicated `effect_applied` events, depending on the canonical source model. Attempt counts and event delivery counts are separate metrics.

`eventId` and core content remain unchanged across resends. Fields like delivery count, collector ingestion time, or storage location should sit in separate delivery metadata without mutating the original event.

The outbox needs monitoring for lag, retry counts, and backlog. Never mark "stored in audit store" merely because bytes were written to a socket or an unconfirmed response lacked appropriate durability guarantees.

In this design, temporary unavailability of the centralized audit store can increase backlog without losing local evidence. If durable storage at the source fails, do not continue creating audit-mandatory effects by ignoring the error.

## 11. Time, ordering, and evidence integrity

### 11.1. Do not use one timestamp for every meaning

| Timestamp field | Meaning |
| --- | --- |
| `scheduledFor` | Logical time the action became eligible or planned to be decided. |
| `triggeredAt` | Time the scheduler dispatched the work, if traceability is needed. |
| `attemptStartedAt` | Time an attempt started. |
| `decisionAt` | Time server-side business checks and decisions occurred. |
| `recordedAt` | Time the source created the record per defined semantics. |
| `ingestedAt` | Time the centralized store received the event. |
| `externalObservedAt` | Time the system learned an external result. |

Store timestamps with time zones/UTC and preserve local schedule details when needed to explain business periods. Never trust client clocks to decide whether something is due.

Machines experience clock skew and events can arrive out of order. Never infer causality solely by sorting timestamps across multiple services. Use causation links, operation IDs, revisions, and sequences appropriately.

Per-aggregate sequences help detect gaps within defined stream scopes. Observed gaps may result from delayed delivery, filters, or expired retention; reconcile before concluding tampering. Do not demand a global sequence if the architecture does not provide one.

### 11.2. Tamper resistance and limits of hash chains

Combined measures include:

- Application accounts may only append events through a restricted write path, never arbitrarily editing or deleting audits.
- Separate business data operations from audit store administration appropriately.
- Independent replicas, write-once retention policies, and protected checkpoints when requirements demand them.
- Transport security and event source authentication.
- Monitoring access, exports, and administrative operations on the audit store.

Hash chains can help detect history edits when start/end values or checkpoints are held in a trusted location. If an attacker can alter events, the entire chain, and the single checkpoint, they can recompute the chain. A hash stored alongside the data does not by itself prove the data is unmodified.

Signatures/MACs verify origin and content within the corresponding key model, but they do not prove the producer logged every action or that business decisions were correct. Combine completeness reconciliation and separation of duties, not cryptography alone.

## 12. Security and access control for audit data

Audit logs can expose object names, tenant relationships, authorization policies, and business activity. They therefore require their own authorization model.

### 12.1. Minimize sensitive data while keeping explainability

Prefer structured fields and allowlists. Never record passwords, cookies, access tokens, signing keys, full payment details, or entire payloads by default.

To verify approved content, store identifiers, revisions, and digests alongside access-controlled content records. A digest does not automatically anonymize low-entropy data: values from small domains can still be guessed and re-hashed.

Free-text reasons are untrusted data. Bound length, use structured serializers, and encode on output so newlines, delimiters, or HTML cannot forge extra events. Never concatenate input strings into audit lines or queries.

If a request claims an unauthorized tenant or target object, security events must distinguish the authenticated tenant from the self-declared target identifier in the request. Never file a forged event under a victim tenant merely because the sender supplied that tenant ID.

### 12.2. Querying, exporting, and retention

- Enforce audit read permissions by tenant, scope, and field sensitivity.
- Apply permission filters before pagination, counting, and aggregation; avoid leaking total counts or metadata about other tenants' activity.
- Record trails for sensitive audit reads/exports under policy.
- Restrict editing, deleting, and altering retention policies; exceptional operations require authorization and trails.
- Define retention periods at the source, centralized store, backups, and exported files per real requirements.

Do not hardcode a fixed retention day count as if it were universal across all industries. Policy-driven deletion must also preserve explainability for time spans still under retention commitments.

## 13. Investigation and completeness reconciliation

Suppose a complaint alleges "the scheduler released inventory twice." An investigation flow might be:

1. Identify tenant, reservation, and hold generation from authoritative data.
2. Find operations by business effect key, not only keyword searches in logs.
3. Link operations to occurrences, attempts, schedule revisions, and authority bases.
4. Compare before/after states, versions, and changed stock quantities.
5. Check replay events, duplicate deliveries, and audit forwarding lag.
6. Reconcile against current inventory/operation data and any compensating events.

Example of a valid timeline:

| Time | Event | Interpretation |
| --- | --- | --- |
| 08:01:01 | `ATT-901` started | An attempt; does not yet prove an effect. |
| 08:01:02 | `OP-61` and `EVT-5045` committed together | Released 2 units once. |
| 08:01:03 | Worker lost connection before ack | Can lead to job redelivery. |
| 08:01:10 | `ATT-902`, `DUPLICATE_OBSERVED`, references `OP-61` | No new effect. |
| 08:02:00 | Collector received `EVT-5045` again | Duplicate event delivery, not a second release. |

Two attempts and two audit deliveries do not mean two effects.

Periodic reconciliation can verify:

- Applied operations have corresponding source audit events and outbox links.
- `effect_applied` events point to valid operations in the same tenant and content.
- Operations/events exist at the source but remain missing from centralized storage past thresholds.
- Materialized or policy-expected periods have clear outcomes, skip reasons, or pending states.
- Schedule edits, ownership transfers, and manual replays have required evidence.

Not every scheduler tick creates an effect. Reconcile against defined work-period, misfire, and catch-up contracts rather than concluding audits are missing merely because one minute lacked a release event.

## 14. Testing attack and failure scenarios

Tests must verify both business mutations and durable evidence. Merely verifying a logger function was called does not prove the audit persisted properly after commit.

| Scenario | How to construct in the test environment | Expected verification outcome |
| --- | --- | --- |
| Identity/tenant spoofing | Add `approvedBy`, `actorId`, or another tenant to schedule management requests. | Audit pulls identity from authenticated source; claimed values never become authority proof. |
| Sensitive schedule edit | Change scope, expiration, or permission model. | Before/after revisions, principal, and required diff details recorded. |
| Skip approval check | Invoke execution path bypassing mandatory conditions. | No unauthorized effect; accurate denial decision recorded. |
| Owner/permissions revoked | Dispatch work then revoke permissions before effect gate. | Action blocked; event identifies permission basis and reason. |
| Extended after scheduling | Increment expiry revision before worker processes stale message. | Not released under old expiry; audit shows superseded version. |
| Purchase finalization racing with expiration | Synchronize two threads at check/write point. | Inventory invariant upheld; audit describes winning effect and other thread's decision. |
| Two workers processing concurrently | Have two attempts process the same hold generation. | At most one operation applies; other attempt is not misrecorded as a new effect. |
| Audit write failure in transaction | Induce audit persistence error before commit. | Reservation, inventory, and operation roll back together per policy. |
| Record decision then throw exception | Create a `BLOCKED` branch that rolls back. | Test detects lost event; implementation must persist decision within chosen boundary. |
| Lost commit response | Disconnect when unknown whether commit succeeded. | Query by business key before concluding; never record final failure blindly. |
| Committed but unacked | Kill worker after commit then redeliver. | Old operation recognized; duplicate evidence recorded; no new release. |
| Centralized audit store outage | Cut off event forwarding path. | Source audit stays durable, backlog tracked, and forwarding recovers. |
| Same eventId, different content | Resend old ID with altered payload. | No silent overwrite; conflict alert raised. |
| Log injection | Inject newlines, delimiters, or HTML into reason. | No forged events created and no content executed on render. |
| Cross-tenant audit read | Query directly, paginate, count, or export for another tenant. | No out-of-scope data, counts, or metadata leaked. |
| Unauthorized edit/delete | Use app account to try editing stored events. | Storage permissions block operation or detection records per protection model. |
| Out-of-order event delivery | Reorder transport or skew timestamps. | Queries still use proper causation/sequence; never infer from ingestion time alone. |
| Secret leak via errors | Trigger exception with payload containing a test token. | Diagnostic logs, audits, and messages exclude that secret. |
| Partially successful batch | Build batch of valid, finalized, and blocked objects. | Summary matches per-group outcomes; never labels entire batch as applied. |

For contention, use repeatable barriers or synchronization points rather than sequential calls. For audit failures, inspect data after rollback and after recovery, not just the exception.

## 15. Practical exercise

An expiration-release schedule runs revision 6. A worker committed expiring `RES-41`, operation `OP-61`, and event `EVT-5045`, but disconnected before acking. The centralized audit store is lagging and does not display the event yet. An operator clicks replay, and the new attempt discovers the existing operation.

Determine:

1. Can it be concluded that no release occurred because centralized storage lacks the event?
2. Should the replay spawn a new operation merely because it has a new `attemptId`?
3. Should the replay attempt's event record `APPLIED` or `DUPLICATE_OBSERVED`?
4. If the publisher resends `EVT-5045`, how should the audit store handle it?
5. What data is needed to prove only one effect occurred?

Resolution guidance:

- Reconcile authoritative sources: operation, reservation, inventory, source audit, and outbox. Temporary absence in the collector does not prove non-commit.
- The business effect key remains the reservation and corresponding hold generation. A new attempt grants no new release authority.
- Record `DUPLICATE_OBSERVED` and link `OP-61`; do not add it to new effect counts.
- Preserve the same `eventId` and content; the collector recognizes duplicate delivery. If the same ID arrives with different content, handle as an integrity conflict.
- Link before/after states, released quantity, the single operation, attempts, and delivery events to explain the full timeline.

Scheduled action auditing has value when it accurately describes what the system knew and committed, along with the authorization basis and versions behind that decision. When evidence is stored atomically, forwarded with deduplication, and reconciled against business data, operators can tell one real effect apart from multiple tries without losing accountability trails.
