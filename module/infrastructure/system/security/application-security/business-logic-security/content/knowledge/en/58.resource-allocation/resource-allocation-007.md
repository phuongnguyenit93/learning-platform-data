# Allocation audit — Auditing Resource Allocation

## 1. What problem does allocation audit solve?

In the **Resource Allocation** chapter, an allocation represents the right to occupy an amount of resources for a subject and a business purpose: reserving seats for an order, granting job execution slots, reserving storage for a tenant, or allocating processing budget for a project.

**Allocation audit** is the recording, protection, and verification of the history of decisions and changes related to that right of occupancy. The goal is to answer: who requested or executed the allocation, on which object, based on what permissions and conditions, how state and resource quantities changed, and what outcome was actually committed.

In business-logic security, an invalid allocation can be performed through an API that is completely valid syntactically. Users may attempt to bypass approvals, alter tenants, repeat requests, return resources multiple times, or exploit races to exceed quotas. Audit history must expose these action sequences, rather than merely logging the line "request succeeded".

Running example: each tenant has a pool of ten job execution slots. An allocation reserves three slots, then begins running, and finally returns the slots to the pool. The system must prove that the allocation was granted with proper authorization, state transitions were valid, and the three slots were returned only once.

Auditing supports abuse detection, incident investigation, and reconciliation. It does not replace object-level authorization, state machines, transactions, or idempotency mechanisms in the primary processing flow. A system with thorough logs can still allow invalid allocations if it fails to block violations at decision time.

## 2. Distinguishing audit, operational logs, ledgers, and reconciliation

| Component | Primary question | Characteristics |
|---|---|---|
| Business audit | Who did what, to which object, based on what decision, and with what outcome? | Structured; links actor, action, object, revision, and result |
| Operational logs | How did the process run and where are technical errors? | Stack traces, latency, retries, network errors; may be sampled or rotated |
| Resource ledger | What balance do resource quantity movements sum up to? | Has quantity recording and reconciliation rules; can be the authoritative source if designed that way |
| Trace | Which services did a request pass through? | Correlates calls and timing; may not contain complete business decisions |
| Reconciliation | Are the sources consistent with one another? | Compares allocations, pool balances, audit records, or runtime state at a consistent point |

These components may share correlation identifiers, but they do not automatically replace one another. For instance, sampled traces are insufficient as a mandatory audit history. Conversely, an audit event indicating release does not explain the cause of a network failure without related operational telemetry.

If the audit store is only a replica for investigation, explicitly designate the authoritative source of current state. Using an event log as the source to rebuild state is a broader architectural decision requiring complete events, ordering, schema versioning, and replay procedures. Do not implicitly turn a few audit rows into an event-sourcing system.

## 3. Business invariants for audit history

Assume the pool does not overcommit, has fixed capacity, and every slot belongs to one of four groups:

```text
capacity = available + reserved + active + release_pending
```

`release_pending` still occupies capacity because the old job has not yet been confirmed stopped or had its usage rights disabled. If there are faulty resources, maintenance, dynamic capacity, or multi-dimensional quotas, the model must add the corresponding quantities.

Alongside resource invariants, audit invariants are required:

| Invariant | Implementation meaning |
|---|---|
| Every state transition in audit scope has exactly one corresponding outcome record | Constrained by allocation identifier and transition revision; retries do not create extra success records |
| A success record exists only if the business change committed | Persist the event atomically in the same transaction as the change, or use an equivalent atomic mechanism |
| Committed changes do not lose history just because the event forwarder crashes | Have durable local audit and/or outbox before reporting completion per contract |
| Actor, tenant, and resource quantities are not arbitrarily declared by the client | Obtained from the authentication context and authoritative business data |
| History is never edited to erase actions that occurred | Correction records reference old events; write, delete, and retention permissions are strictly separated |
| Reading audit records does not open a path to object-level authorization bypass | Enforce tenant, allocation, and field permissions when querying, exporting, or downloading history |
| Duplicate or out-of-order events do not corrupt analysis results | Use stable event IDs, object revisions, and gap-handling mechanisms |

The "exactly one record" invariant here applies to **committed state-transition events in the authoritative audit source**. The forwarding system may deliver the same event multiple times; multiple request attempts may also produce multiple attempt records. Do not conflate all of those into a single notion of "one log".

### Example of valid history

To keep things easy to follow, assume no other allocations modify the pool during the following sequence:

| Allocation revision | Event | Resulting state | Available delta | Available after |
|---|---|---|---:|---:|
| 1 | `ALLOCATION_RESERVED` | `RESERVED` | -3 | 7 |
| 2 | `ALLOCATION_ACTIVATED` | `ACTIVE` | 0 | 7 |
| 3 | `ALLOCATION_RELEASE_REQUESTED` | `RELEASE_PENDING` | 0 | 7 |
| 4 | `ALLOCATION_RELEASED` | `RELEASED` | +3 | 10 |

A release request resent after revision 4 does not create a revision 5 carrying the effect of adding three more slots. It may create an attempt record indicating a duplicate request was received and return the already-terminated outcome.

The states and event names above are an illustrative model. A real system must clearly define which states occupy capacity, which states are terminal, and which events are allowed to change balances.

## 4. Recording attempts, decisions, and committed outcomes

Three categories of information serve different purposes:

1. **Attempt:** the system received a request or notification.
2. **Decision:** the system allowed, denied, or could not yet decide based on permissions, state, and policy.
3. **Committed transition:** business state actually changed and the transaction committed.

A request that passes authorization can still roll back due to a revision conflict or pool update failure. Therefore, do not write `ALLOCATION_RELEASED` to an external store right after checking permissions and treat it as the final outcome.

| Scenario | Appropriate record | What must not be inferred |
|---|---|---|
| User requests to reserve three slots | Attempt of the reserve action | Does not prove three slots were granted |
| Permission denied | Decision with a code like `OBJECT_ACCESS_DENIED` | Must not be treated as the allocation having changed |
| Guard requiring approval fails | Decision with a code like `APPROVAL_REQUIRED` | Holding a generic role does not equate to permission to allocate |
| Reserve transaction commits | `ALLOCATION_RESERVED` tied to the new revision | Do not rely solely on an HTTP status code from a proxy |
| Stop request accepted | `ALLOCATION_RELEASE_REQUESTED` | Does not prove the runtime has stopped using the slots |
| Stop confirmed and slots returned successfully | `ALLOCATION_RELEASED` | Does not implicitly imply a refund occurred |
| Client retries after losing response | New attempt linked to the old operation | Not a new allocation or new release |

### Denials also need evidence, but not written in the wrong transaction

If a denial audit record is written inside the same transaction and an exception is thrown causing rollback, that record may also be rolled back. The flow recording attempts or decisions must be designed independently of the rejected transaction, such as through a separate controlled durable write path.

Never allow an unauthorized request merely because writing the denial log failed. At the same time, monitor failures on the audit write path to avoid a state where the system rejects properly yet loses all trace of abuse attempts.

For sensitive data, client responses can be standardized to limit leaking object existence. Internal audit logs can retain more detailed reason codes under appropriate access controls.

## 5. Designing audit event content

A good event contains enough context to explain the change without copying the entire request, tokens, or entity.

| Group | Sample fields | Authoritative source and purpose |
|---|---|---|
| Event identity | `event_id`, `event_type`, `schema_version` | System-generated; distinguishes events and decodes payloads |
| Scope | `tenant_id`, `allocation_id`, `pool_id` | From the allocation and verified context |
| Executing party | `actor_id`, `actor_type`, `initiated_by` | Distinguishes the initiating user from the executing service |
| Subject gaining or losing rights | `owner_id`, `workload_id` | Does not implicitly equal the actor |
| Correlation | `operation_id`, `request_id`, `causation_id` | Links retries, decisions, jobs, and events causing changes |
| State transition | `previous_state`, `new_state`, `allocation_revision` | Taken from data protected inside the transaction |
| Resource quantity | `quantity`, `unit`, `available_delta` | Actual applied quantity; clear sign conventions |
| Decision | `decision_code`, `policy_version`, `approval_id` | Policy and approval trail if applicable |
| Timestamps | `occurred_at`, `recorded_at` | Distinguishes business timestamp from target-store ingestion time |
| Execution source | `service_id`, `runtime_resource_id`, `generation` | Useful for asynchronous jobs and stale callbacks |

Not every event has all fields. For example, an attempt for a non-existent allocation has no authoritative `pool_id`. Represent missing data explicitly instead of filling client-supplied values into fields expected to be verified.

### Example release completion event

```json
{
  "event_id": "evt-07f4",
  "event_type": "ALLOCATION_RELEASED",
  "schema_version": 1,
  "tenant_id": "tenant-a",
  "allocation_id": "alloc-815",
  "pool_id": "pool-cpu-a",
  "owner_id": "user-27",
  "actor": {
    "actor_id": "release-worker",
    "actor_type": "SERVICE",
    "initiated_by": "user-27"
  },
  "operation_id": "op-629",
  "request_id": "req-903",
  "causation_id": "evt-release-requested-815",
  "allocation_revision": 4,
  "previous_state": "RELEASE_PENDING",
  "new_state": "RELEASED",
  "quantity": 3,
  "unit": "execution_slot",
  "available_delta": 3,
  "decision_code": "RUNTIME_STOP_CONFIRMED",
  "policy_version": "allocation-policy-12",
  "runtime_resource_id": "workload-502",
  "generation": 18,
  "occurred_at": "2026-11-22T02:10:00Z"
}
```

Identifiers in the example are illustrative only. In a real system, the event ID must remain stable when re-forwarding the same event. `recorded_at` can be added by the target audit store upon ingestion; never use ingestion time at the target store to simulate commit order at the source.

`initiated_by` must be preserved across the workflow using trusted data. An arbitrary header like `X-Acting-User` is insufficient proof of which user a service is acting on behalf of.

### How should before/after values be stored?

For allocation state, before/after values and revision are direct context of the transition. For the pool's `available_before` and `available_after`, record them as verified figures only when obtained from the atomic change itself or an appropriate locked region.

Do not read the pool balance before the transaction, compute `after = before + delta` in memory, and record it as committed fact. Another allocation may have modified the pool in the meantime. If a reliable balance at the moment of change is unavailable, recording the actual delta along with the source revision is clearer than an inaccurate snapshot.

### Reasons, permissions, and approvals

Distinguish user-entered `user_reason` from system-determined `decision_code`. The string "approved by manager" in a request does not prove a valid approval exists.

If rules require approval, the audit record should reference the approval record tied to the exact allocation, action, scope, and still-valid revision. Record the policy version along with the decision facts needed to explain the outcome; recording only role names at investigation time can be misleading because permissions may have changed since the event.

## 6. Binding success audit to the business transaction

A common flaw is updating the allocation first and then sending the audit record directly over the network:

```text
1. Commit changes to allocation and pool.
2. Send event to the audit system.
3. Process crashes or network fails before delivery succeeds.
```

The result is that resources changed hands or were returned without corresponding evidence in the target store. Reversing the order is also flawed: sending a "released" event first, then having the business transaction roll back.

A design sharing a single database can execute within one transaction:

```text
BEGIN
  Lock or conditionally update the current allocation.
  Check object-level authorization and guards on authoritative data.
  Transition state, update revision and resource quantities.
  Write transition audit with a stable event_id.
  Write outbox referencing the same event_id if forwarding is needed.
COMMIT
```

If writing a mandatory audit or outbox entry fails, the transaction must roll back per the chosen policy. This makes business success and durable local evidence coexist or not exist together.

### Constraints preventing two outcome records for one transition

Minimal schema example in PostgreSQL syntax, dedicated to committed state-transition events:

```sql
CREATE TABLE allocation_transition_audit (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    allocation_id UUID NOT NULL,
    allocation_revision BIGINT NOT NULL CHECK (allocation_revision > 0),
    event_type TEXT NOT NULL,
    previous_state TEXT,
    new_state TEXT NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    available_delta BIGINT NOT NULL,
    actor_id TEXT NOT NULL,
    operation_id UUID NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL,
    UNIQUE (tenant_id, allocation_id, allocation_revision)
);
```

This example assumes each allocation revision corresponds to exactly one transition event in the table. If a single change generates multiple distinct event types, redefine the identifier model rather than dropping the constraint and hoping there are no duplicates.

The attempts table should have its own rules because multiple valid attempts can reference the same allocation revision. `payload` fields still require schema and input validation; a JSON type does not automatically guarantee valid contents.

A unique constraint only prevents two rows from sharing the same key. It does not ensure the application recorded every event, enforced policy correctly, or matched deltas to pool updates. Those properties come from controlled write flows, transactions, and additional checks.

### Java service sketch

The following code illustrates finalizing release after obtaining evidence that the runtime has stopped. It is a sketch using abstract repositories and policies, not a standalone program:

```java
@Transactional
public ReleaseResult finalizeRelease(
        ServiceActor actor, StopEvidence evidence) {
    Allocation allocation = allocations.lockInTenant(
        actor.tenantId(), evidence.allocationId()
    ).orElseThrow(NotFoundException::new);

    policy.requireCanFinalizeRelease(actor, allocation);
    evidencePolicy.requireAuthenticAndMatching(evidence, allocation);

    if (allocation.status() == RELEASED) {
        return ReleaseResult.alreadyReleased(allocation.id());
    }
    if (allocation.status() != RELEASE_PENDING) {
        throw new InvalidTransitionException();
    }

    long nextRevision = allocation.revision() + 1;
    allocations.markReleased(allocation, nextRevision);
    pools.returnWithinCapacityOrThrow(
        allocation.tenantId(), allocation.poolId(), allocation.quantity()
    );

    AllocationEvent event = events.releaseCommitted(
        actor, allocation, evidence, nextRevision
    );
    transitionAudit.insert(event);
    outbox.insert(event.id(), event);
    return ReleaseResult.released(allocation.id());
}
```

In this sketch, all repository writes must participate in the same transaction; state-change and capacity-return operations must detect conflicts or invariant violations and throw exceptions causing rollback. `releaseCommitted` builds a record describing the outcome that only becomes durable truth when the transaction commits; do not emit external success notifications right when constructing the event object.

Evidence validation must verify the exact source, allocation, resource ID, and generation. Valid signatures belonging to an old run still must not be used to terminate a new allocation.

If a transaction retries after a deadlock or conflict, only the event from the final committed attempt survives. Rollback and retry configuration must suit the framework in use; never catch exceptions and proceed to commit partial changes.

## 7. Forwarding, idempotency, and event ordering

The outbox bridges the gap between the business transaction and event emission, but it does not automatically guarantee each event is delivered only once.

A worker can send an event successfully and crash before marking it sent. Upon restart, it sends the same event again. The target audit store must recognize the duplicate `event_id` and not create another business transition.

```mermaid
sequenceDiagram
    participant A as Allocation service
    participant D as Database
    participant W as Outbox worker
    participant S as Audit store
    A->>D: Transaction: update allocation + pool + audit + outbox
    D-->>A: Commit
    W->>D: Read unforwarded events
    W->>S: Send event_id E
    S->>S: Write E if absent
    S-->>W: Confirm stored
    W->>D: Mark as forwarded
    Note over W,S: If worker crashes before the last step, E may be resent
```

### Deduplication must also protect projections

If a consumer both stores events and increments statistical counters, new-event detection and projection updates must occur in the same appropriate transaction:

```text
BEGIN
  Attempt to insert event_id into inbox with unique constraint.
  If already present: finish without applying the delta again.
  If new event: update projection and store audit payload.
COMMIT
```

Do not update counters first and mark `processed` afterward, because a crash between the two steps will cause retries to apply the delta again. Likewise, do not record `processed` before ensuring the projection has been durably updated.

Request idempotency keys and event IDs play different roles. A request key identifies an intent at the API; an event ID identifies an event already recorded by the source. Retrying a request does not necessarily generate a new transition; re-forwarding an event must preserve the same event ID.

If the same event ID appears with a different payload, do not silently treat it as a normal duplicate. This can be an identifier collision, a data conversion bug, or a sign of event tampering; reject or quarantine per policy and raise an alert.

### Ordering by object, not by global clock

Timestamps assist investigation but are insufficient to determine causal order across services. Clocks can drift, events can arrive late, and batches can be replayed.

- Use `allocation_revision` to verify transition ordering for a single allocation within the defined model.
- Use `causation_id` to link an outcome event to the request or event that caused it.
- To explain the balance sequence of an entire pool, design a separate pool ordering or ledger mechanism with matching consistency. Revisions of one allocation do not order all other allocations in the pool.
- For out-of-order arrivals, store the original record and mark it as missing predecessors, then wait or reconstruct per rules. Do not fabricate missing transitions.

For example, the target store receiving revision 4 before revision 3 does not prove the system skipped the release-request step. First check latency, outbox gaps, and history at the source. Conversely, if the source is also missing revision 3 in a model requiring every transition to be recorded, that is a discrepancy requiring investigation.

Do not confuse rolled-back revisions with history gaps. Identifiers generated from sequences can have gaps without losing data. Only enforce contiguous checks when the object's versioning model itself genuinely guarantees contiguity.

## 8. Protecting audit records from tampering and unauthorized access

Audit data is sensitive because it can reveal tenant structure, access permissions, active resources, approver identities, and internal operations.

### Read and write authorization

Application accounts should hold only the permissions necessary for writing audit records as designed. Separate event-write permissions from permissions to edit or delete history; strictly control administrative accounts and maintenance tools separately.

If using an append-only mechanism, specify where it is enforced: database permissions, dedicated write APIs, storage zones, or policy-backed tamper-resistant storage. A code convention of "never call UPDATE" is insufficient to stop someone with database credentials from modifying data.

Endpoints like the following also require object-level authorization:

```http
GET /allocations/{allocationId}/audit
GET /tenants/{tenantId}/allocation-audit
POST /allocation-audit/exports
```

Check permissions when creating an export, during processing per policy, and when downloading the result. Hard-to-guess download URLs or knowing an event ID are not authorization mechanisms. Pagination, filters, and total counts must also not leak data outside the permitted scope.

Users may be allowed to view history of their own allocations, but not internal control codes, investigator identities, or content from other tenants. Field masking must follow clear policies without altering the authoritative original record.

### Controlling content and sensitive data

Do not store access tokens, cookies, secret keys, or full authentication headers. For client-generated idempotency keys, consider storing a suitable representative value instead of putting raw values into every analytics store; never treat a key as identity or proof of authority.

Text fields like cancellation reasons may contain sensitive data, newline characters, or forged log-like content. Use structured records, enforce length limits, and encode properly upon display. Never concatenate raw user strings directly into log lines or HTML interfaces.

Data minimization does not mean stripping all context. Retain enough identifiers and decision facts for investigation, alongside appropriate retention, masking, and cleanup policies. This lesson does not assume a single universal legal retention period for every system.

### Hash chains, signatures, and limits of evidence

A tamper-detection mechanism can link records using hashes:

```text
record_hash = H(domain_separator || canonical_event_bytes || previous_hash)
```

Define canonicalization, field ordering, timestamp representation, number formatting, and schema versioning before computing hashes. Concatenating strings without clear delimiters can create ambiguous interpretations.

A hash chain detects tampering when compared against a trusted anchor. If an attacker can alter the entire store and recompute the whole chain, the chain itself does not prove integrity. Protect or store checkpoints in an independent trust domain if required by the threat model.

HMACs or signatures help verify origin and content within the assumptions of key management. They do not prove an allocation decision was business-valid, do not stop a signing-capable source from writing false content, and do not automatically detect omitted events.

Similarly, append-only protection after writing does not prove the application wrote honestly in the first place. If an account can alter allocations outside the controlled flow, add write-permission restrictions, centralized state-transition paths, change monitoring, or independent reconciliation. Choices must match the threat actors the system needs to defend against.

## 9. Reconciliation and detecting logic abuse

Audit records are valuable when they can be turned into concrete verification questions. For example: does total available slots match occupied allocations; who revoked someone else's allocation; were any approvals bypassed; how many times did the same allocation succeed in returning capacity?

### Three-way reconciliation

For a pool, compare:

1. **Business state:** allocations and occupied quantities according to the state machine.
2. **Balances or ledger:** capacity, available quantity, and recorded movements.
3. **Actual resources:** which jobs the runtime still has using resources, and with which generation.

Audit provides the history explaining discrepancies between sources. For instance, the database showing `RELEASED` while the runtime is still running the same generation is a different problem from the runtime having stopped while the event has not yet reached the analytics store.

Reconciliation requires a consistent read point. Use an appropriate snapshot or fully-known watermark per source/partition, depending on architecture. Never assume a single timestamp suffices as a consistency boundary across all services.

If reconciling from a lagging target audit store, distinguish "not yet received all data" from "missing event at the source". Never automatically adjust production balances using a projection that is still missing events.

### Delta replay requires opening balances and complete coverage

In a model with a complete delta ledger:

```text
available_at_end
  = available_at_start
  + sum of available_delta of valid events in the period
```

The formula is meaningful only when the opening balance is known, no movement types are omitted, duplicates are removed, and period boundaries are accurate. If capacity changes, resources enter maintenance, or manual adjustments occur, those movements must also be modeled.

Do not sum every `quantity` field in the audit log: a job-activation event may carry `quantity = 3` while `available_delta = 0`; summing `quantity` would corrupt the balance. Units must also match—for instance, slots must not be added directly to storage bytes.

### Signals requiring investigation

| Signal | Possibility to check | Context to reduce false positives |
|---|---|---|
| Repeated denials on another user's allocation | ID enumeration or object-level authorization probing | Client bugs, permission changes, and tenant scope |
| Rapid reserve-then-cancel loops | Hoarding resources to cause starvation or bypassing limits | Legitimate failing jobs; reservation duration; impact on other users |
| Multiple successful releases for the same allocation | Idempotency flaw or concurrent update bug | Whether valid partial releases exist; operation IDs and cumulative quantities |
| Critical change missing a valid `approval_id` | Approval bypass | Whether the policy in effect at that time actually required approval |
| Callbacks from an old generation | Delayed notification or replay | Current execution run and verified sender |
| Discrepancy between pool and sum of allocations | Lost updates, direct edits, or modeling gaps | Read snapshot, sync lag, and capacity changes |
| Mass revocations by an administrative actor | Privilege abuse or operational incident | Approved procedures, scope, and change reasons |
| Duplicate event ID with different payload | Content tampering or event emission bug | Schema, canonicalization, and evidence at the source |

A signal is typically an investigation lead, not definitive proof of user intent. Automated blocking mechanisms need their own criteria and workflows to avoid widespread disruption from incomplete data.

### Corrections must leave history

When a discrepancy is discovered, do not edit the old event to the "correct" content and erase traces. Write a new correction or adjustment referencing the related record and reason, along with an authorized actor and approval if required by policy.

Balance adjustments must go through a controlled business operation with its own invariants. A correction entry in the audit log only explains verified facts; it does not by itself make the runtime stop or make the database balance update correctly.

## 10. Handling audit system failures

Failure policies must be defined in advance per operation type, rather than applying a blanket rule of "keep running if audit fails" or "halt the entire system on any log store error".

| Failure | Behavior suited to this lesson's transaction model |
|---|---|
| Unable to write mandatory local transition audit | Do not commit business change; return appropriate error and alert |
| Unable to write mandatory outbox entry in the same transaction | Roll back changes so events needing forwarding are not lost |
| Central audit store temporarily unreachable | If local evidence and outbox are durable, may continue per policy; monitor backlog |
| Unauthorized request while decision-write path fails | Still reject the request; trigger configured fallback logging or alerting path |
| Consumer receives unsupported payload | Quarantine or retry per error type; preserve original and alert, do not mark analysis complete |
| Storage full or backlog exceeds threshold | Apply load-shedding policy, pause related operations, or switch to a defined mode |

For emergency releases to stop harmful jobs, if a special path is needed, design usage permissions, scope, fallback evidence, and resynchronization beforehand. Never add a client-supplied `skipAudit=true` branch as a quick fix.

Metrics to observe include forwarding lag, age of oldest unsent event, outbox size, quarantined event count, local audit write errors, and unexplained revision gaps. Counting only total events per minute can miss a partition or tenant that has stopped recording.

## 11. Testing audit under attack and failure scenarios

Tests must examine business outcome, audit content, read permissions, and retry behavior simultaneously. Merely asserting that a logger was called does not prove history is accurate or durable.

| Scenario | Outcome to prove |
|---|---|
| Client alters `actor_id` or `tenant_id` in body | Audit still takes identity and scope from verified sources; actor cannot be spoofed |
| User A queries B's allocation audit outside permitted scope | Rejected or filtered strictly to scope; neither total counts nor sensitive content leaked |
| Holds generic role but lacks mandatory approval | Operation does not commit; decision shows guard failed |
| Audit write succeeds but pool update fails in the same transaction | No committed success transition or half-applied resource change remains |
| Mandatory audit write fails after allocation update | Entire transaction rolls back |
| Commit succeeds but client loses response | Retry does not create a second success transition or return resources again |
| Multiple concurrent requests with different keys on the same allocation | Only the winning transition has an outcome event; other attempts are classified accurately |
| Worker resends the same event multiple times | Target store has only one transition record and projection applies delta once |
| Same event ID with different payload | Conflict detected, not silently overwritten or ignored as a valid duplicate |
| Event arrives out of order | No wrong state inferred from timestamps; gap detected and recovered by revision |
| Runtime sends stale callback with valid authentication | Does not terminate the new generation; logs reason callback was rejected |
| Rejected request followed by main transaction rollback | Attempt/decision evidence requiring retention still persists per separate design |
| User-entered reason contains newlines or HTML | No forged logs created and content does not execute when displayed |
| User with application privileges tries to edit or delete audit records | Blocked by permission model; special administrative privileges are monitored separately |
| Export created, then user permissions change | Download permissions and data scope follow policy at usage time |
| Target store goes down and recovers | Committed events are not lost; backlog drains without duplicating outcomes |
| History replay at a reconciliation point | Balance is accurate after deduplication, given opening balance and all movement types |
| Post-incident correction | New adjustment with reference exists; original history is not silently replaced |

### Quantitative test for repeated release

Create a pool with a capacity of ten slots and an allocation holding three slots so `available = 7`. Move the allocation through active usage and pending-release states, then send multiple concurrent completion confirmations and replay already-processed notifications.

Outcomes must satisfy:

```text
allocation.status = RELEASED
pool.available = 10
number of ALLOCATION_RELEASED transitions for that termination = 1
sum of available_delta for that termination transition = +3
number of times projection applies that event's delta = 1
```

There may be multiple attempts or notification deliveries, but never multiple return effects. Concurrency tests require real database transactions and connections; mocks returning a fixed state do not prove locks or unique constraints work properly.

### Injecting faults at critical boundaries

Kill the process at key points: before commit, after commit but before response, after sending the event but before marking the outbox, and after updating the projection but before the consumer acknowledges the message.

After recovery, it must be clear which transitions committed, which events need re-forwarding, and which deltas were already applied. If a step lacks durable evidence sufficient to distinguish cases, fix the design rather than guessing from timestamps.

## 12. Design self-check questions

Before putting allocation audit into production, the development team should be able to answer:

1. Is audit used to explain decisions, reconcile balances, or serve as the source to rebuild state? What is the authoritative source for each purpose?
2. Which actions require transition events, attempts, or decisions, including when rejected?
3. Where are actor, tenant, resource quantities, policy version, and approvals sourced from?
4. What mechanism ensures committed changes always have corresponding evidence while rolled-back changes are never recorded as successful?
5. By which identifiers and within what scope are request retries and duplicate event deliveries recognized?
6. How does the target store handle identical duplicate events, duplicate IDs with differing payloads, and out-of-order events?
7. Who can read, export, edit, or delete audit data; where are special privileges monitored?
8. What data must be masked or omitted; what information must be kept to explain decisions at the time they occurred?
9. When audit fails or lags, which operations continue and based on what durable evidence?
10. What snapshot or completeness watermark does reconciliation use, and how are post-discrepancy adjustments recorded?

Allocation audit is valuable when history links permissions, decisions, and resource changes that actually occurred; is durable enough to recover from faults; is protected well enough to support investigations; and is clear enough to verify business invariants with concrete data.
