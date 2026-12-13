# Fulfillment audit trail

## 1. What must an audit trail answer?

In the **Fulfillment Rules** chapter, an audit trail is the sequence of records that helps explain how an order was dispatched from a warehouse, delivered, or granted benefits. When duplicate delivery, bypassed approvals, or unauthorized dispatch are discovered, the system must be able to answer:

- Who or which service requested and executed the action?
- Which exact order, order line, quantity, and warehouse did the action apply to?
- Which permissions and business conditions were checked?
- What version was the data at when the decision was accepted?
- Which transaction committed and which tasks were dispatched externally?
- What did the warehouse or carrier report, and through which evidence source?
- Is a record a new execution, a retry of an old command, or a duplicate notification?
- Are there signs of missing, modified, deleted, or unauthorized access to history?

A single log line saying "order shipped" is usually insufficient. It does not reveal who sent the command, what quantity was authorized for dispatch, whether approval was still valid, or whether the "delivered" status came only from an unverified callback.

Audit does not replace preventive controls. The system must still enforce state machines, object-level authorization, transactions, and idempotency. Audit's role is to preserve evidence of relevant decisions and events so they can be verified and abuse can be detected.

## 2. Distinguishing intent, decision, and impact

### 2.1. Do not collapse everything into "success"

Consider the fulfillment flow of an order:

```text
User submits request
    -> system checks permissions and eligibility
    -> transaction accepts fulfillment
    -> worker sends command to warehouse
    -> warehouse accepts task
    -> goods are handed over
    -> delivery to customer is confirmed
```

Each step proves a different fact.

| Record | What is known | What cannot yet be concluded |
| --- | --- | --- |
| `RELEASE_ATTEMPT_RECEIVED` | System received an invocation attempt for the command | Caller is authorized or order is eligible |
| `RELEASE_REJECTED` | Command was rejected with a reason code | Any business state change succeeded |
| `FULFILLMENT_ACCEPTED` | Transaction accepted the task and claimed resources per design | Goods have left the warehouse |
| `DISPATCH_SEND_ATTEMPTED` | Worker attempted to send the command | Warehouse received or executed it |
| `WAREHOUSE_ACCEPTED` | Valid acceptance confirmation received from warehouse | Handed over to carrier |
| `HANDOVER_CONFIRMED` | Handover evidence satisfies policy | Customer has received the goods |
| `DELIVERY_CONFIRMED` | Delivery evidence meets integration conventions | All disputes regarding receipt have been resolved |

Event names must reflect the level of evidence. Do not record `SHIPPED` merely because a shipping label was generated. Do not record `FULFILLMENT_SUCCEEDED` before the transaction is decided, leaving that record alive independently after rollback.

### 2.2. Distinguishing an observation from a recognized business fact

A callback may report "handed over", yet the system must still check:

- Origin and message integrity.
- Integration account and tenant scope.
- Task ID, tracking number, order, and associated quantity.
- Duplicate, late, or history-conflicting events.
- Conditions permitting a state update.

"Notification received" should be distinguished from "business event recognized". A rejected callback may still need a safe trace recorded, but it must not become evidence that goods were dispatched.

Even an authenticated notification proves that the integration source reported an occurrence; it does not eliminate the possibility that the source system or a warehouse operator recorded something erroneously. Audit must preserve the provenance and limitations of evidence.

## 3. Audit trail, application log, outbox, and event sourcing

| Component | Primary purpose | Business security notes |
| --- | --- | --- |
| Application log | Debugging errors, performance, and technical operations | May lack business structure or rotate early |
| Security attempt log | Records attempts, rejections, spoofing, or anomalies | Must survive independently of rollback on rejected operations |
| Business audit trail | Stores explainable business decisions and transitions | Must bind to resource, actor, version, and evidence |
| Transactional outbox | Stores intent to emit events/commands in the local transaction | Delivery may repeat; does not prove external impact on its own |
| Event sourcing | Uses event stream as source of state per system design | Ordinary audit is not implicitly a complete source for replay |

These components can share identifiers for correlation, but they should not be treated as the same thing.

For example, an outbox's `published=true` field only reflects publish status according to the publisher's convention. It does not prove the warehouse dispatched the goods. An audit trail may also store only the data needed to explain decisions, making it insufficient to reconstruct all state via replay.

You do not need to convert the entire system to event sourcing to have a good audit trail. You need to define clearly which facts are stored, which source is authoritative, and how to prove those facts committed.

## 4. Identifying invariants verifiable through audit

Audit should be designed from the rules to be protected rather than adding a few log fields after building the API.

Examples of fulfillment invariants:

1. Only a user or service authorized for the exact order and warehouse may have a fulfillment request accepted.
2. Cancelled orders, orders without sufficient payment per policy, or unapproved orders must not create new fulfillment tasks.
3. Claimed quantity does not exceed the remaining obligation of each order line.
4. A task has a stable identifier; retries do not create additional equivalent business tasks beyond allowed scope.
5. Accepting fulfillment must accompany corresponding claims, state transitions, and outbox entries within the same local consistency boundary.
6. Handover is not recognized without evidence matching the exact task.
7. Replacement delivery, recall, or remediation must be recorded as distinct actions rather than erasing initial history.

From this, the evidence to retain follows:

| Invariant | Required evidence |
| --- | --- |
| Object-level authorization | Authenticated principal, tenant, warehouse scope, policy/authorization-decision reference |
| Business eligibility | Order version, approval, payment evidence, holds, and applied policy |
| Quantity bounds | Order line, claimed quantity, claimId, and relevant versions |
| No duplicate tasks | commandId, fulfillmentRequestId, idempotency link, and accepted outcome |
| Valid state transitions | Before/after state and aggregate version |
| Sourced external effects | Source system, integration account, event ID, and verified evidence reference |

It is not necessary to copy all source data into the audit. You can keep a minimal snapshot and references to versioned evidence, provided they remain retrievable throughout the investigation window.

If a reference only points to a row that is continually overwritten, months later it may no longer explain the original decision.

## 5. Designing identifiers to trace causal chains

### 5.1. Each identifier type has a role

| Identifier | Meaning |
| --- | --- |
| `attemptId` | A single request receipt or processing attempt |
| `commandId` | An identified business command |
| `fulfillmentRequestId` | An accepted fulfillment task |
| `eventId` | A specific event/audit record |
| `causationId` | The event or command that directly caused the current record |
| `correlationId` | Groups records belonging to the same traceable flow |
| `aggregateVersion` | Committed change order within a managed aggregate |
| `sourceEventId` | Event identifier provided by an external system |

A client timeout and retry may create two `attemptId` values, yet both must link to the same `commandId` and `fulfillmentRequestId` if it is a retry of an already-accepted command.

Do not use `correlationId` as proof of resource access authorization. It is purely correlation data; externally supplied values must undergo format validation, size limits, and untrusted-input handling.

### 5.2. Example causal chain

```text
attempt-a1
    -> command-c7
    -> fulfillment-f9
    -> audit-event-e1: FULFILLMENT_ACCEPTED, version 1
    -> outbox-event-o2: RequestWarehouseFulfillment
    -> send-attempt-s1: timeout
    -> send-attempt-s2: retry same fulfillment-f9
    -> provider-event-p8: warehouse confirms receipt
    -> audit-event-e2: WAREHOUSE_ACCEPTED, version 2
```

Two transmissions do not mean two executions. If the warehouse returns two independent task IDs for the same `fulfillment-f9`, that is a conflict requiring reconciliation, not a reason to create a new fulfillment.

### 5.3. Explicitly record initiator and executor

For operations spanning multiple services, distinguish:

```text
initiatedBy = staff member who requested dispatch
executedBy = fulfillment service
sourceSystem = warehouse system when confirming receipt
```

Executor identity comes from server authentication or verified service identity. Initiator information propagated across hops must be protected by trusted delegation/context mechanisms, rather than read from an arbitrary header and treated as truth.

When acting on behalf of someone else, store the proper delegation chain: who delegated, who executed, and in what scope. Recording only "system" for every step destroys the ability to distinguish legitimate automation from privilege abuse.

## 6. Structured audit data model

### 6.1. Core fields

A record of a committed business change typically needs:

```text
identity:
    eventId, tenantId, orderId, fulfillmentRequestId

causality:
    commandId, causationId, correlationId

transition:
    eventType, fromState, toState, aggregateVersion

actor:
    actorId, actorType, initiatedBy, producerService

decision:
    reasonCode, policyVersion, businessRevision
    minimal snapshot or versioned evidence reference

external evidence:
    sourceSystem, sourceEventId, evidenceRef

time:
    occurredAt, recordedAt
```

For a fulfillment acceptance event, the snapshot may include order lines and claimed quantities, warehouse, reservation references, payment evidence, and approval. Do not store tokens or card details to prove payment.

Not every field is needed for every event type, yet each type's contract must be explicit. A `FULFILLMENT_ACCEPTED` lacking quantities or policy version may be insufficient to explain the decision; a handover confirmation event requires evidence references from the warehouse/carrier.

### 6.2. Illustrative schema

The following schema uses PostgreSQL syntax to illustrate **committed changes of the fulfillment aggregate**. It is not a complete migration for an entire system and is not intended to mix all request attempts into the same version sequence.

```sql
CREATE TABLE fulfillment_audit (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    fulfillment_request_id UUID NOT NULL,
    order_id UUID NOT NULL,

    aggregate_version BIGINT NOT NULL
        CHECK (aggregate_version > 0),

    command_id UUID NOT NULL,
    causation_id UUID,
    correlation_id VARCHAR(128),

    event_type VARCHAR(80) NOT NULL,
    from_state VARCHAR(40),
    to_state VARCHAR(40) NOT NULL,

    actor_id VARCHAR(128) NOT NULL,
    actor_type VARCHAR(32) NOT NULL,
    initiated_by VARCHAR(128),
    producer_service VARCHAR(100) NOT NULL,

    reason_code VARCHAR(80) NOT NULL,
    policy_version VARCHAR(80),
    business_snapshot JSONB NOT NULL,

    source_system VARCHAR(100),
    source_event_id VARCHAR(160),
    evidence_ref VARCHAR(240),

    occurred_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (
        tenant_id,
        fulfillment_request_id,
        aggregate_version
    )
);

CREATE INDEX fulfillment_audit_order_lookup
ON fulfillment_audit (
    tenant_id,
    order_id,
    recorded_at,
    event_id
);
```

Accompanying contract:

- Each state change in this aggregate increments the version and has exactly one corresponding audit event.
- Retries do not create a new state transition merely to note that a retry happened; attempts are recorded in the appropriate attempt stream.
- The first event may have `from_state = NULL` when creating the task.
- Other order changes belonging to the order aggregate need their own version sequence, separate from fulfillment versions.
- If foreign keys exist, deletion policies must not accidentally cascade-delete audit records when orders or tasks are deleted.
- Publishing status, checkpoints, and delivery counts are managed outside the immutable audit record.
- Snapshots require a schema/version and content validation rather than becoming an arbitrary dump of the entire request.

The unique constraint helps detect two events claiming the same version. It does not by itself prove no event was missed, that the caller was authorized, or that the snapshot data is accurate.

### 6.3. Do not substitute current state for decision-time evidence

For example, an audit storing only:

```json
{
  "eventType": "FULFILLMENT_ACCEPTED",
  "orderId": "order-42",
  "paymentRef": "payment-8"
}
```

If record `payment-8` is updated later, an investigator cannot tell what state the payment was in at the time of release.

Evidence needs to preserve a version or minimal snapshot, for example:

```json
{
  "orderBusinessRevision": 12,
  "lines": [
    {
      "lineId": "line-3",
      "quantity": 2,
      "claimId": "claim-71"
    }
  ],
  "warehouseId": "warehouse-a",
  "paymentEvidenceRef": "payment-evidence-8-v4",
  "approvalRef": "approval-19",
  "reservationEvidenceRef": "reservation-27-v6",
  "policyVersion": "fulfillment-policy-7"
}
```

This example is audit data, not a payload permitted to be sent to an API to prove eligibility. The server builds the snapshot itself from authoritative data.

## 7. Writing success audits in the same transaction

### 7.1. The dual-write problem

The following design has a gap:

```text
1. Commit fulfillment acceptance.
2. Call remote audit service.
3. Audit service fails or process crashes.
```

As a result, assets may be fulfilled without decision evidence where expected.

Reversing the order does not solve it either:

```text
1. Write remotely to audit that it was accepted.
2. Business transaction rolls back.
```

This time history claims success even though the task was not accepted.

For data residing in the same database, an appropriate boundary is:

```text
BEGIN
    verify authorization and invariants on protected data
    create fulfillment request
    claim corresponding quantities and allocations
    transition order/task state
    write business audit
    write outbox
COMMIT
```

If mandatory audit fails to write, the transaction must not accept the task. If commit succeeds, local audit already exists even if the pipeline forwarding to the analytics system is lagging.

### 7.2. Java example

The code is an illustrative business skeleton. It assumes order, claim, reservation, fulfillment, audit, and outbox reside in the same database transaction; do not apply verbatim to resources spanning multiple services.

```java
@Transactional
public AcceptResult acceptFulfillment(
        VerifiedActor actor,
        ReleaseCommand command) {

    Order order = orders.lockForTenant(
                    actor.tenantId(), command.orderId())
            .orElseThrow(OrderNotFoundException::new);

    access.requireCanRelease(actor, order);

    // Gather and protect data used for decision-making.
    ReleaseFacts facts = releaseFacts.lockAndLoad(order, command);
    EligibilityDecision decision = eligibility.evaluate(actor, facts);
    decision.requireAllowed();

    UUID fulfillmentId = ids.newFulfillmentId();
    UUID auditEventId = ids.newEventId();

    Fulfillment fulfillment = Fulfillment.accepted(
            fulfillmentId,
            order.id(),
            command.commandId(),
            1L);

    fulfillments.insert(fulfillment);
    ClaimReferences claims = quantities.claimAllOrThrow(
            fulfillmentId, facts.releasePlan());

    reservations.allocateAllOrThrow(
            fulfillmentId, facts.reservations());

    orders.markFulfillmentRequestedOrThrow(
            order.id(), command.expectedOrderVersion());

    FulfillmentAuditEvent auditEvent = auditFactory.accepted(
            auditEventId,
            actor,
            fulfillment,
            facts,
            claims,
            decision,
            trustedClock.instant());

    auditRepository.append(auditEvent);

    outbox.appendReleaseCommand(
            fulfillmentId,
            command.commandId(),
            auditEventId,
            facts.releasePlan());

    return new AcceptResult(
            fulfillmentId, "RELEASE_PENDING", auditEventId);
}
```

Implementation conditions that must not be skipped:

- `VerifiedActor` is constructed from the authentication context, not deserialized directly from the body.
- `releaseFacts` and write operations together enforce a locking/version protocol so decisions do not rely on stale data.
- Claim and state-transition functions check updated row counts, source state, and business bounds.
- Exceptions cause the entire transaction to roll back under the actual configuration.
- The idempotency layer identifies commands before creating a new task and stores outcomes consistently with the transaction; the example does not yet show that layer.
- A retry of an already-committed command must resolve to the old task rather than invoking the branch creating a new `fulfillmentId`.
- Audit is built from server-side facts, never from a client-supplied JSON string.
- Commands to the warehouse are sent only after commit via the outbox.
- `auditEventId` in the response is only a reference; the user still needs authorization to view audit details.

If a centralized audit pipeline is mandatory under system policy, durability requirements and failure behavior must be defined. Do not implicitly assume an HTTP call to an audit system after commit is atomic audit logging.

### 7.3. Auditing external command dispatches

A network send can have an unknown outcome:

```text
worker sends command
warehouse receives it
response is lost
worker sees only a timeout
```

Worker-side audit should record "timeout/unknown outcome" rather than asserting the warehouse did not execute it.

When receipt confirmation or completion evidence arrives from the warehouse, write the corresponding record per the result-handling protocol. If the warehouse executed it while local recording failed, use the same task identifier to query/reconcile.

A local transaction cannot guarantee that a network call and audit writes across multiple systems succeed or roll back together.

## 8. Retaining traces of rejected attempts and processing errors

### 8.1. Why writing and then throwing an exception can lose audit records

An error-prone example:

```java
@Transactional
public void release(...) {
    if (!allowed) {
        auditRepository.appendRejected(...);
        throw new BusinessRuleViolation(...);
    }
}
```

If the exception rolls back the transaction, the rejection record may also be rolled back. An attacker could generate thousands of attempts while history retains none of them.

One way to organize this is to have the request-handling boundary receive the outcome after the business transaction ends, then record the attempt audit via an appropriate independent mechanism.

Do not blindly copy a "new transaction" annotation without checking configuration, call boundaries, and actual framework behavior. What must be ensured is that writing the trace is not swept into the rollback of the rejected operation.

### 8.2. Classifying outcomes properly

| Observed outcome | Appropriate record type |
| --- | --- |
| Policy determines caller lacks authorization | `RELEASE_REJECTED`, authorization reason code |
| Order does not meet verified eligibility conditions | `RELEASE_REJECTED`, business reason code |
| Required data not yet retrieved | `RELEASE_DEFERRED` or pending state per contract |
| Technical error with confirmed transaction rollback | `PROCESSING_FAILED` |
| Timeout at boundary where commit status is unknown | `OUTCOME_UNKNOWN`, followed by lookup via commandId |
| Retry finds already-committed outcome | `REPLAY_RESULT_RETURNED`, linked to old task |

Do not record `RELEASE_REJECTED` merely because sending the response to the client failed after the transaction committed. That would make history contradict the task that was actually accepted.

### 8.3. Recording audit failures without opening business permissions

If the attempt-logging mechanism fails, a rejected request must still be rejected. Do not use audit failures as an excuse to bypass authorization or eligibility.

The system needs policies for durable buffering, alerting, load shedding, and pipeline recovery. You cannot claim "zero audit loss" if you only buffer in memory and drop records when full.

For flows at risk of spam, combine rate limits, aggregate metrics, and pipeline protection mechanisms. If sampling is applied to diagnostic data, it must be clearly separated from mandatory business records and security evidence.

## 9. Retries, duplicate events, and non-uniform ordering

### 9.1. One action, multiple observations

A command can be observed multiple times across different boundaries:

```text
client retry
publisher resend
broker redelivery
consumer reprocess
provider sends duplicate webhook
```

Audit should preserve necessary observations without turning them into multiple executions.

Valid example:

```text
attempt 1 -> command C -> fulfillment F -> ACCEPTED version 1
attempt 2 -> command C -> returns result of fulfillment F
webhook P -> WAREHOUSE_ACCEPTED version 2
duplicate webhook P -> records duplicate receipt, does not increment business version
```

Assigning a new `eventId` on each webhook receipt is insufficient to prevent duplicate processing. You must retain `sourceEventId` and the source's scope, such as integration account together with event identifier.

If a provider emits multiple event types for the same task, event-based deduplication does not replace task-based business checks. Two events with different codes can still describe the same effect.

### 9.2. Inbox and business audit

An integration processor may execute:

```text
BEGIN
    identify unprocessed source event in inbox
    load and protect relevant fulfillment
    verify whether event is eligible to apply
    update state when a valid change exists
    write business audit if there is a change
    record inbox processing outcome
COMMIT
```

If an event is duplicated, do not create a second state-transition audit record. You may increment receipt counters or record a separate attempt/receipt per retention policy.

If an event has a valid source yet conflicts with business rules, preserve the verified evidence and a "pending reconciliation" or "not applicable" outcome in the appropriate stream. Do not discard the trace just because it does not match the state machine.

An inbox record alone does not prove the event was applied. You must distinguish received, verified, processed, and business outcome.

### 9.3. Multiple kinds of timestamps

| Time field | Interpretation |
| --- | --- |
| `occurredAt` | Time the source or application believes the event occurred |
| `recordedAt` | Time the local system recorded it per convention |
| `ingestedAt` | Time the centralized pipeline received the record |

Clocks can drift, networks can lag, and events can arrive late. Timestamps sent by providers must retain clear provenance; they must not be treated as an absolute global clock across the entire system.

`recorded_at DEFAULT CURRENT_TIMESTAMP` in a schema is likewise not proof of global commit order. Timestamp semantics depend on the database and how time is obtained.

Within an aggregate, use versions and causal links to interpret order. Across aggregates or services, store causal links rather than assuming sorting by timestamp will produce an accurate global history.

### 9.4. Do not backfill the past to make history look neat

If evidence arrives today that the warehouse handed over goods yesterday:

- Keep the occurrence time declared by the source.
- Keep the actual time the system received and recognized the evidence.
- Record the event at a new local version.
- Link to the relevant task and evidence.

Do not alter the timestamp of an old record to make it look as though the system knew about the event yesterday.

If a previous conclusion is found to be wrong, record a corrective or compensating event referencing the old record. Preserving "what the system believed at each point in time" is critical when investigating logic bugs.

## 10. Protecting audit from modification, deletion, and tampering

### 10.1. Identifying who can affect evidence

Threats may include:

- Users sending spoofed `actorId`, state, or reason in requests.
- Staff with operational access attempting to erase traces of their actions.
- Compromised application accounts writing invalid records.
- Database-privileged users updating or deleting history.
- Pipelines dropping, duplicating, or altering data during transit between systems.
- Viewers accessing audit across tenant boundaries or bulk-downloading sensitive data.

No single control solves all of these threats.

### 10.2. Separating append and read permissions

One organizational approach:

- Application accounts may only append audit records through controlled paths.
- Standard operational tools are not granted permissions to modify or delete history.
- Read accounts for investigation are scoped by tenant and function.
- Bulk data exports or privileged accesses are themselves audited.
- Administration of the audit store is separated from fulfillment-processing permissions where appropriate.

Application-level append-only controls reduce accidental modification, but do not stop higher-privileged actors in infrastructure. Permission policies, storage, backups, and verification must match the threat model.

Do not build a "history" table with a free-form update API and call it immutable history.

### 10.3. Detecting tampering with digests and hash chains

A digest bound to data can help detect tampering if the original digest is protected. However, storing `hash(payload)` right next to the payload does not prevent someone with write access from altering both.

A per-aggregate hash chain has the conceptual form:

```text
eventHash[n] =
    H(
      domain
      + canonicalEvent[n]
      + previousEventHash
    )
```

Real implementations must define unambiguous encoding, including protected fields, numeric/time representations, and canonicalization. Avoid ad-hoc string concatenation or depending on unspecified JSON field ordering.

Limitations to understand:

- The same chain requires a serialization mechanism to avoid two uncontrolled competing branches.
- A hash chain does not prove the input data was truthful.
- Anyone able to rewrite the entire chain can recompute hashes unless an independently protected checkpoint exists.
- Tail truncation may go undetected if you only read the remaining records.
- A valid chain does not prove the system did not omit an event in the first place.

You can add checkpoints protected in a separate administrative domain, signatures or HMACs with proper key management, and overwrite-resistant storage as needed. Each approach still requires managing permissions, keys, lifecycles, and verification procedures.

A checkpoint only attests up to the position it covers. Do not infer that all records generated after the latest checkpoint enjoy equivalent protection.

Do not write signing/HMAC keys into logs or the same data store readable by anyone able to edit the audit. When using key versioning, retain enough information to verify older records per policy.

### 10.4. Appending evidence rather than deleting false traces

For example, the warehouse erroneously sends a handover confirmation and then retracts it. An appropriate history could be:

```text
version 3: HANDOVER_CONFIRMED
version 4: HANDOVER_DISPUTED, references event of version 3
version 5: RECONCILIATION_RESOLVED
```

Current state must be updated according to dispute-handling rules. Audit preserves the statements and decisions over time.

That is not a reason to keep all personal data indefinitely. Data minimization must be built in from the start, with clear retention/redaction processes if needed. Data handling must not silently turn into rewriting business decision history.

## 11. Access control, sensitive data, and retention

### 11.1. Audit contains valuable data for attackers

History can reveal:

- Customer, order, and warehouse relationships.
- When high-value goods are dispatched.
- Approval rules and blocking reasons.
- Staff identifiers and internal operational procedures.
- References to payment or delivery evidence.

Therefore, audit-viewing endpoints must enforce tenant and resource authorization checks just like other business APIs. Knowing an `eventId` or `correlationId` does not grant access rights.

Customer-facing pages may show only appropriate status history such as "order received", "processing", "handed over". Internal investigation history may include additional details while still remaining restricted by role.

### 11.2. Data minimization from the outset

Prefer:

- Internal identifiers or references instead of full addresses and payment details.
- Structured reason codes instead of free text containing secrets.
- References to an access-controlled evidence store.
- Sanitized and length-bounded values for externally supplied fields.
- Encryption and access control for evidence requiring protection.

If source payloads must be retained for signature verification or investigation, isolate sensitive evidence into an appropriately controlled store. Audit only contains links and necessary metadata.

Hashing an email or phone number does not automatically make the data unidentifiable; the value space may be guessable and records remain linkable. Do not use "already hashed" as an excuse to export data broadly.

For data written to logs or UIs, properly handle control characters and escaping. A client-supplied reason may contain newlines or misleading text; never allow it to masquerade as a new system record.

### 11.3. Retention and queryability

Retention periods must be defined based on business needs, investigations, and applicable data policies. Do not arbitrarily copy application log retention to business audit.

Consider:

- Lifetimes of disputes, returns, and reconciliation jobs.
- Retaining versioned policies and evidence.
- Hot data for fast lookups and long-term archival storage.
- Restoration, verification, and authorization after archiving.
- Personal data policies and expired references.

When slicing an audit chain for archiving, preserve metadata about the moved scope and corresponding checkpoints. If the system keeps only a recent slice online, UIs and verification tools must know the earlier segment is archived to avoid falsely reporting missing records.

## 12. Using audit to investigate a suspected duplicate delivery

### 12.1. Reconstruct the chain by identifiers, not by counting log lines

Suppose a customer reports receiving two packages for the same order. Initial history might show:

```text
11:00:00  attempt A1 requests fulfillment for order O42
11:00:01  fulfillment F90 accepted, version 1, claims 2 items
11:00:03  worker sends F90, timeout
11:00:08  worker resends F90
11:00:09  warehouse confirms task W5 for F90, version 2
11:00:12  webhook confirming W5 resent, no state transition created
11:15:00  handover evidence H1, version 3
```

Two transmissions and two webhooks do not prove duplicate delivery. You must determine how many independent fulfillment obligations, claims, warehouse tasks, and handover proofs exist.

Follow-up questions:

1. Is there one or multiple `fulfillmentRequestId` values?
2. Are there multiple claims for the same quantity portion?
3. If there is a second task, was it an approved replacement delivery or a rule-violating task?
4. Did two transmissions of the same requestId get mapped by the warehouse into two different task IDs?
5. What does the handover evidence for each package say about order lines and quantities?
6. Were there any admin tools or direct operations outside the standard audit path?

If there is only one local fulfillment yet the warehouse created two distinct tasks, the investigation focuses on the warehouse's deduplication and execution protocol. If there are two local fulfillments claiming quantities exceeding the obligation, the focus is on invariants, transactions, and the write paths that accepted them.

### 12.2. Querying history within the proper scope

Example query after verifying permission to view the order's audit:

```sql
SELECT
    event_id,
    fulfillment_request_id,
    aggregate_version,
    event_type,
    from_state,
    to_state,
    actor_id,
    command_id,
    causation_id,
    occurred_at,
    recorded_at,
    evidence_ref
FROM fulfillment_audit
WHERE tenant_id = :authorized_tenant_id
  AND order_id = :authorized_order_id
ORDER BY
    fulfillment_request_id,
    aggregate_version;
```

This ordering allows reading each aggregate cleanly without claiming a global chronological order across all fulfillments.

Then correlate command, outbox, receipt, and warehouse evidence via defined identifiers. Do not merely search for the `orderId` string in application logs: an integration step may use a task ID or tracking number without repeating every identifier.

### 12.3. Recording investigation findings as supplemental evidence

If a task is determined to have been created erroneously:

- Keep the original acceptance record intact.
- Record the finding, impact scope, and reconciliation evidence.
- Execute appropriate remediation commands such as stop, recall, return, or replacement delivery.
- Link remediation actions back to the event and task that caused the issue.
- Track actual outcomes of the corrective measures.

Do not edit history to make an erroneous task look as if it "never existed". That destroys root-cause traceability and can cause the system to reissue assets under the assumption the obligation was never fulfilled.

## 13. Verifying completeness of the audit pipeline

### 13.1. Useful reconciliation checks

Under a contract of one event per fulfillment version change, you can verify:

- Existing aggregates have a corresponding creation event.
- The last version in audit matches the current version within the inspected data scope.
- There are no version gaps in the unarchived history per the defined contract.
- The final state in audit matches the corresponding aggregate state.
- Acceptance events have associated claims and warehouse dispatch intents.
- Confirmations from the warehouse have evidence sources and map to the right task.
- Events in the centralized pipeline trace back to local records.

A check that "max version equals current version" is insufficient to detect missing events in the middle. You must check the sequence, retention scope, and checkpoints.

Gaps in technical database sequences can occur due to rollbacks or sequence-allocation mechanisms. Do not treat every missing number as proof of lost audit; rely on the business version contract.

### 13.2. Reconciliation must account for lag and read boundaries

If reading business state and reading the centralized audit store occur at different times, a discrepancy may simply be pipeline lag.

Reconcile against snapshots, watermarks, or scopes confirmed as fully transferred. Reports should distinguish records awaiting ingestion, failing export, or genuinely absent at the source.

Do not treat the absence of a record in a search system as proof that the original transaction lacked an audit. When reaching conclusions, return to the authoritative local source and related evidence.

### 13.3. Monitoring lag, errors, and access

Metrics and alerts may include:

- Number of mandatory audit write failures.
- Audit transfer lag from source to query store.
- Age of the oldest record awaiting export.
- Number of events with invalid schema or unverified source.
- Version, state, or quantity conflicts.
- Events with actors outside expected authorization scope.
- Audit views or exports exceeding normal usage baselines.
- Administrative operations altering write, delete, or storage-retention permissions.

Do not dump full sensitive audit records into broad alert channels. Alerts should contain identifiers and authorization-controlled investigation links.

## 14. Abuse and failure testing matrix

Tests must prove both record accuracy and linkage to business effects.

| Scenario | How to test | Required outcome |
| --- | --- | --- |
| Spoofed actor | Send self-declared `actorId`, `initiatedBy`, or headers | Audit uses verified identity/context; not overwritten |
| Wrong tenant | Tenant A user acts on or views Tenant B history | Rejected; no out-of-scope evidence leaked |
| Wrong warehouse permission | Out-of-scope staff calls release | No successful task; appropriate rejection trace recorded |
| Bypassed approval | Request release for an unapproved order | No success audit; exact rejection reason code recorded |
| Mandatory audit fails | Inject audit insert failure in transaction | Claim, state, and outbox roll back together |
| Outbox fails | Audit insert succeeds but outbox write fails | Success audit in that transaction also rolls back |
| Post-commit failure | Lose response after acceptance | Retry finds old task; no new acceptance event added |
| Unknown commit | Simulate connection error at commit boundary | No false conclusion; query/reconcile by commandId |
| Write rejection then roll back | Reject command and end transaction | Rejection trace persists via designed independent mechanism |
| Attempt pipeline fails | Make attempt-logging mechanism unavailable | Does not turn rejected command into allowed; raises alert |
| Client retry | Send same key and payload multiple times | Multiple attempts may exist, only one business task |
| Key swap | Generate new key to re-request the same goods portion | State machine and quota prevent duplicate issue; audit reflects true outcome |
| Duplicate webhook | Replay same source event | Does not increment business version a second time |
| Wrong-source webhook | Invalid signature/account or task mapping | Does not recognize state; preserves appropriate rejected-source trace |
| Late event | Old evidence arrives after newer steps | Preserves both source time and recording time, does not rewrite past |
| Two concurrent updates | Two commands modify the same fulfillment | Version sequence aligns with committed transactions |
| Snapshot mutated later | Update source data after release | Audit still explains decision-time data/policy |
| Record tampering | Modify a field within protected scope | Verification detects tampering per designed integrity mechanism |
| Chain rewrite | Modify data and recompute hashes in source store | Independent checkpoint/attestation detects within covered scope |
| Tail deletion | Delete records already covered by checkpoint | Verification against checkpoint detects missing data |
| Log injection | Send reason containing newlines/control characters | Does not forge records or corrupt display |
| Unauthorized export | Attempt to download audit/evidence outside duties | Blocked and access logged per policy |
| History archiving | Move head of chain to archive storage | Can still retrieve, verify, and understand data scope |
| Correcting wrong event | Retract a handover confirmation | Linked corrective event exists; initial history not silently deleted |

### 14.1. Testing failure points around transactions

For the fulfillment acceptance command, deliberately inject faults:

```text
after creating request
after claiming one line
after allocation
after inserting audit
after inserting outbox but before commit
after commit but before response
```

Read back data after the transaction ends. Before commit, no partial piece of a successful task may remain behind. After commit, the full decision and task must be retrievable via stable identifiers.

Tests must verify actual transaction configuration. Seeing only annotations or mocks returning success does not prove rollback behavior or database constraints.

### 14.2. Testing via investigation questions

Pick a random task and require investigation tools to reconstruct:

```text
initiator
permissions and scope checked
data/policy at time of acceptance
claimed quantities
commands sent
external outcomes
retries and corrections
```

If you have to guess from state names or look up an overwritten data row, the audit does not yet meet the goal of explaining decisions.

A history with many rows can still lack critical evidence. The yardstick is the ability to answer business questions using data with clear provenance and trust boundaries.

## 15. Design mistakes to avoid

| Mistake | Consequence | How to address |
| --- | --- | --- |
| Recording only "dispatched" | Fails to distinguish command acceptance from actual impact | Use event types reflecting exact evidence levels |
| Trusting client-supplied actor | Abuse can be attributed to someone else | Derive identity from verified authentication and delegation |
| Success audit outside transaction | Can produce tasks missing audit or false success audits | Write local audit in same transaction and emit after commit |
| Rejection audit inside rolled-back transaction | Loses traces of attack attempts | Use an appropriate independent recording mechanism |
| Every retry creates a new task | Confuses multiple transmissions with multiple obligations | Bind attempts to stable command and request |
| Ordering solely by timestamp | Misinterprets late events or clock skew | Use local versions and causal links |
| Storing hash next to data and calling it immutable | Someone modifying both can conceal tampering | Separate permissions and use independent checkpoints per threat model |
| Logging raw requests and tokens | Audit becomes a leak source | Minimal snapshots, evidence store, and access control |
| Deleting history when fixing mistakes | Loses investigation trail and unintentionally reopens obligations | Record linked adjustments/compensations referencing original record |
| Treating audit as a preventive control | Abuse still happens even though traceable | Enforce invariants and permissions before accepting actions |

## 16. Self-assessment questions

1. Is the audit recording an attempt, a committed decision, or a confirmed impact?
2. Where does actor identity come from, and can it be overridden by the client?
3. What evidence explains authorization and eligibility for the exact order, warehouse, order line, and quantity?
4. Is the success audit in the same transaction as the business change?
5. Do rejected attempts lose their traces upon rollback?
6. How are retries and duplicate webhooks linked so they are not interpreted as multiple executions?
7. Does the system distinguish occurrence time, recording time, and ingestion time?
8. Who can modify, delete, view, or export history?
9. Which types of modification/deletion can the verification mechanism detect, and what are its limitations?
10. Are old evidence and policies still readable after current data has changed?

A fulfillment audit trail must preserve the relationships among intent, authorization, decision, and impact. When records are structured, written at the proper transaction boundaries, linked by stable identifiers, and protected according to the threat model, they help verify business invariants and investigate logic abuse with concrete evidence.
