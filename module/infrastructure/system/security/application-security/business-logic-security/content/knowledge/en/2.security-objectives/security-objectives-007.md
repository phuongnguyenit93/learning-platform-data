# Traceability of business changes

An order is currently recorded as approved for a total of 900,000 VND. Looking only at the current record, operations staff cannot tell whether this amount existed when submitted for approval or was edited afterward; who edited it; whether the approval decision applies to the current content; or which user request a background payment job relates to.

**Traceability of business changes** connects current state to the actions that produced it. The goal is having trustworthy evidence to reconstruct what happened, identify actors, and check changes against business rules.

In the **Security Objectives** chapter, this lesson places traceability in the context of protecting approval workflows, pricing, object-level permissions, transactions, and idempotency. The focus is designing meaningful business change histories rather than merely collecting massive volumes of technical log lines.

## 1. What must traceability answer?

For an important change, the system should be able to answer:

- **Who initiated and who executed?** A user, scheduled job, integrated service, or someone acting on another's behalf?
- **Which object changed?** Which organization does it belong to, which version, and how does it relate to prior decisions?
- **What did the change mean?** Editing price, submitting for approval, approving, revoking approval, initiating payment, or confirming capture?
- **How do before and after differ?** Which fields changed, which content revision was approved, and what is the financial impact?
- **Why was it performed?** Under which policy or decision; was there a business reason or special override mechanism?
- **When and in what causal chain?** Which processing chain did the event occur in; what command or event was the direct cause?
- **What was the real outcome?** Did the change commit, get rejected, roll back, or wait to verify external effects?

Not every type of data needs the same level of detail. Scope should follow the assets and rules needing protection: money, prices, limits, access permissions, approval states, and entitlement-altering decisions.

### 1.1. Distinguishing types of trails

| Information type | Primary purpose | Example | Limitation when used alone |
| --- | --- | --- | --- |
| Technical logs | Diagnose program execution | Repository call took 20 ms, connection failed | May not reveal business meaning or committed state |
| Distributed traces | Follow execution path across components | Request flowed through API, order-service, payment-service | A successful span does not prove valid capture or data change |
| Business audit | Record meaningful actions and changes | User X approved content revision Y under policy Z | Must ensure completeness, linkage, and record protection |
| Version history | Store content revisions over time | Order has content revisions 7 and 8 | Two snapshots do not necessarily explain who changed them or why |
| Security events | Track security-relevant behavior | Denied due to missing object permission | A blocked attempt differs from an actual business change |

Different trail types complement one another. Never treat `HTTP 200`, a finished span, or an `"approve success"` line logged before commit as sufficient proof that a business operation completed.

Traceability also does not automatically equal absolute non-repudiation. A record bound to an account shows the action was attributed to that account by authentication mechanisms; it does not prove a human's intent, nor does it rule out account takeover or shared credentials.

## 2. Running example: editing price after approval

Suppose an order management system enforces these rules:

1. Authoritative prices and totals are determined on the server.
2. Orders must be approved before payment.
3. Creators cannot self-approve their own orders per organization policy.
4. Approvals bind to a specific content revision.
5. Editing content that affects the approval decision must invalidate the old approval or be rejected by policy.
6. One payment obligation must not be charged twice due to retries.

The system distinguishes **aggregate version** (the order's mutation version) from **content revision** (the content version referenced by approval decisions). These two numbers may increment according to different rules.

A valid history might look like:

| Order version after change | Content revision | Action | Meaningful outcome |
| --- | --- | --- | --- |
| 12 | 7 | Submit for approval | Content 7 with total 1,000,000 VND awaits approval |
| 13 | 7 | Authorized user approves | Approval valid for content 7 |
| 14 | 8 | Authorized user edits price | Total changes to 900,000 VND; old approval invalidated; order returns to draft |
| 15 | 8 | Resubmit for approval | Content 8 awaits new decision |
| 16 | 8 | Authorized user approves | New decision bound to content 8 |

Storing only `updatedBy`, `updatedAt`, and current status loses most of the information above after subsequent updates.

If history shows the order moved from version 13 to 14 yet kept approval for content 7 and was then paid under content 8, there is concrete basis to investigate a specific violation. Without linked history, detecting and evaluating violations becomes far harder.

Audits aid investigation and divergence detection. State transition guards and permission checks must still proactively block unauthorized changes; logging an improper price edit does not make that edit safe.

## 3. Writing invariants for the traceability mechanism itself

An audit system can exist yet fail its purpose. Testable requirements should be set for it too.

| Code | Traceability invariant | Violation symptom |
| --- | --- | --- |
| T1 | Every business change in mandatory scope has a corresponding canonical trail | Order altered via admin API with no history |
| T2 | Committed changes and mandatory audit records are bound by the designed atomic mechanism | State changes while audit is lost when logging system goes down |
| T3 | No canonical event claims a change committed if the transaction rolled back | `ORDER_APPROVED` success record exists, yet order was never approved |
| T4 | Actor, organization, and change source come from matching trusted context | Client sends `approvedBy=admin` and is logged as the real approver |
| T5 | Changes can be linked to versions, operations, and related causes | Know who called the API, but not which content revision was approved |
| T6 | Retries and event redelivery do not distort real change counts in canonical history | One decision recorded as two independent approvals |
| T7 | Permissions to edit, delete, read, and export audits are policy-restricted | Price editor can delete trails or view another organization's data |
| T8 | Records remain readable and queryable throughout the defined retention window | Data remains, yet schema or referenced content version is lost |

"Canonical trail" here means the source the system uses to record established business events. An event may be replicated to multiple systems; those replicas are not new business changes.

One command can also produce multiple meaningful events. Do not enforce "one audit event per request" across every case. What is needed is identifying events and linking them to the same business operation or change.

## 4. Choosing recording units by business meaning

### 4.1. Record actions instead of only SQL statements

A line saying "table orders was updated" does not explain a decision. An event such as `ORDER_APPROVED` or `ORDER_COMMERCIAL_TERMS_CHANGED` is clearer because it describes the action in business language.

For example, one price edit might simultaneously:

```text
Change total: 1,000,000 → 900,000 VND.
Increment content revision: 7 → 8.
Transition state: APPROVED → DRAFT.
Invalidate approval reference for content 7.
```

This can be represented by a single event encompassing related changes, or multiple events linked by the same operation. The model must make clear these stemmed from one decision to amend commercial terms, rather than disconnected update rows of unclear origin.

### 4.2. Storing before and after states alone is not always enough

Two snapshots show how data changed. Yet answering *why* may also require action type, reason, actor, policy version, originating command, and what the approver actually saw.

If referencing a content version instead of storing full snapshots inline, that version must persist, remain protected, and stay retrievable across the reconciliation window. Referencing an overwritable record does not preserve historical meaning.

### 4.3. Handling batches and compensating changes clearly

A bulk update command should carry a command-level identifier linked to each traceable outcome. If batches permit partial success, audits must accurately reflect which objects actually committed, rather than merely recording "batch succeeded."

When canceling or correcting an old decision, record a new event such as `APPROVAL_REVOKED` or `ORDER_PRICE_CORRECTED`, referencing the related decision. Silently editing past history destroys the ability to reconstruct what happened.

Sync jobs, operational scripts, and admin tools are also in scope if they mutate protected data. If a change path accesses the database directly, design dedicated recording mechanisms and acknowledge attribution limits when only a shared technical account is known.

## 5. Designing the contents of an audit event

No single schema fits every system. However, a critical change event typically needs the following groups of information.

| Group | Illustrative fields | Meaning |
| --- | --- | --- |
| Event identity | `eventId`, `eventType`, `schemaVersion` | Distinguish event, action type, and payload interpretation |
| Scope | `tenantId`, `aggregateType`, `aggregateId` | Identify organization and business object |
| Versioning | `aggregateVersionBefore`, `aggregateVersionAfter`, `contentRevision` | Tie change to state and decided content |
| Actor | Initiator, executing service, delegation reference | Distinguish requester from executing component |
| Processing links | `operationId`, `requestId`, `correlationId`, `causationId` | Connect retries, requests, service chains, and direct cause |
| Timing | `occurredAt`, receive or publish times if needed | Distinguish event times and processing lag |
| Outcome | Result type suited to the event | Distinguish committed, denied, and unknown effects |
| Changes | Before/after values or snapshot reference | Explain actual business impact |
| Decision | Reason code, policy reference, necessary context | Support verifying why action was permitted |

Example canonical event for a committed approval:

```json
{
  "eventId": "audit-2a1f",
  "eventType": "ORDER_APPROVED",
  "schemaVersion": 1,
  "tenantId": "organization-a",
  "aggregateType": "ORDER",
  "aggregateId": "order-2048",
  "aggregateVersionBefore": 12,
  "aggregateVersionAfter": 13,
  "contentRevision": 7,
  "actor": {
    "initiatorType": "USER",
    "initiatorId": "user-42",
    "executorType": "SERVICE",
    "executorId": "order-service",
    "delegationId": null
  },
  "operationId": "operation-771",
  "requestId": "request-004",
  "correlationId": "workflow-909",
  "causationId": "command-approve-771",
  "occurredAt": "2026-11-21T03:15:14.218Z",
  "outcome": "COMMITTED",
  "reasonCode": "STANDARD_APPROVAL",
  "decisionContext": {
    "policyId": "order-approval",
    "policyVersion": "2026-10-01",
    "approvedAmount": "1000000",
    "currency": "VND"
  },
  "changes": {
    "status": {
      "before": "PENDING_APPROVAL",
      "after": "APPROVED"
    },
    "approvedContentRevision": {
      "before": null,
      "after": 7
    }
  }
}
```

In this example, money is represented as a decimal string paired with currency to avoid ambiguity. The system must standardize conventions for numbers, timestamps, and null values.

`occurredAt` may be when the service constructed the event during processing. It is not automatically the exact database commit time. If commit time is required, obtain it from a mechanism with matching semantics rather than naming a pre-transaction clock read `committedAt`.

`outcome=COMMITTED` may only be treated as business truth once the containing transaction has committed. Never emit a similar assertion externally before commit and leave it dangling if the transaction rolls back.

### 5.1. Store enough context without indiscriminate copying

Audits may need amounts, states, and content-version references to explain decisions. That does not mean storing full requests, responses, documents, and all personal data inside every event.

Never log passwords, access tokens, or secret keys. For sensitive data needed in reconciliation, select purpose-built fields, apply proper read permissions, and manage retention periods.

A hash of a snapshot can verify consistency with an existing content revision. A hash alone, once the corresponding content is gone, cannot tell readers the facts needed to explain a decision.

## 6. Identities, reasons, and causal relationships must be trustworthy

### 6.1. Distinguishing the initiator from the executing service

A payment request may be submitted by a buyer, accepted by `order-service`, and executed seconds later by `payment-service`. Logging only `actor=payment-service` loses the initiator. Logging only the buyer loses the executing component.

For operations performed on someone's behalf or for operational support, preserve both identities and delegation links per design. Do not overwrite the executor with the represented user and lose track of delegation.

Obtain identities from authenticated contexts and verified service channels. Client-editable `actorId`, `approvedBy`, or header fields must never become attribution evidence.

IP addresses, user-agents, or devices provide helpful investigative context, yet do not prove human identity. When reading proxy headers, define which proxy boundaries are trusted.

### 6.2. Each identifier type answers a different question

| Identifier | Question it helps answer |
| --- | --- |
| `eventId` | Is this the same event being redelivered? |
| `operationId` | Do these attempts belong to the same logical operation? |
| `requestId` | Which trails belong to the same request invocation? |
| `correlationId` | Which activities belong to the same related flow? |
| `causationId` | Which command or event directly led to this event? |
| `aggregateId` and version | Which version did the object transition from and to? |

A retry may carry a fresh `requestId` yet share the same `operationId`. One `correlationId` may span many actions, objects, and outcomes; never use it as a unique key for a single mutation.

Externally supplied identifiers can help link traces, yet are not proof of authorization. Validate format, scope, and recording rules; authoritative internal identifiers require proper generation or verification mechanisms.

### 6.3. Decision reasons do not replace authorization checks

A note saying "VIP customer" may simply be the operator's assertion. It does not prove the operator was allowed to discount prices or bypass approval.

Separate user-provided business reasons from system verification outcomes and policy references. Free-form text must be structured and safely displayed to prevent log injection or markup tampering when operators review it.

Storing policy versions only helps reconciliation if what that version contained remains known. For decisions needing long-term explanation, preserve policies or relevant decision inputs for the chosen retention window.

## 7. Binding changes and audits with transactions

### 7.1. Two write orderings prone to false histories

```text
Approach A:
Update order and commit.
Send audit to another system.
If send fails → real change occurred without mandatory trail.

Approach B:
Send success-claiming audit to another system.
Update order.
If transaction rolls back → success trail exists for a nonexistent change.
```

Swapping the order of two independent writes does not create atomicity.

When business state and canonical audits reside in the same database with proper transactions, a design can be:

```text
BEGIN
  Verify permissions and business preconditions.
  Update order state with conflict protection.
  Write immutable audit_event for that change.
  Write outbox_message if event must propagate to other systems.
COMMIT
```

For changes mandated to have audits, if writing the canonical audit fails, the mutating transaction must fail under this contract. This is a design choice for those change types, not a demand that every debug log line halt business operations.

### 7.2. Java service illustration

The snippet below illustrates the link between updates, audits, and outboxes. Repositories must share the same transaction and corresponding data source. `OperationContext` was already established, scoped, and validated at the command boundary; it is not metadata trusted straight from the client.

```java
@Transactional
public ApprovalResult approve(
        AuthenticatedActor actor,
        UUID orderId,
        long expectedContentRevision,
        OperationContext operation) {

    Order order = orders.findInTenant(actor.tenantId(), orderId)
            .orElseThrow(OrderNotVisibleException::new);

    policy.requireCanApproveCurrentRevision(
            actor, order, expectedContentRevision);

    OrderAuditSnapshot before = order.auditSnapshot();
    order.approveCurrentContent(actor.userId(), clock.instant());

    int changed = orders.updateIfVersionMatches(
            order, before.aggregateVersion());
    if (changed != 1) {
        throw new ConcurrentOrderChangeException();
    }

    AuditEvent event = auditFactory.orderApproved(
            actor, operation, before, order.auditSnapshot());

    auditEvents.append(event);
    outboxMessages.append(AuditEnvelope.from(event));

    return ApprovalResult.from(order);
}
```

In this illustrative contract:

- `requireCanApproveCurrentRevision` checks object permissions, pending-approval status, no self-approval policy, limits, and content revision.
- `approveCurrentContent` performs the valid state transition, records the approved content reference, and increments the aggregate version per model conventions.
- `updateIfVersionMatches` updates only if the current version still matches while enforcing tenant scope. All update paths on the same aggregate must obey compatible versioning protocols.
- Post-change snapshots must reflect exact persisted values. If versions or timestamps are database-generated, retrieve real values per the storage mechanism before constructing corresponding trails.
- Conflict errors, audit errors, or outbox errors must roll back the transaction per application configuration.

This snippet focuses on audit coupling. If limits or permissions live in other concurrently mutable records, extra coordination is needed to preserve those invariants; checking the order version alone does not protect all related tables.

### 7.3. Outboxes forward events after commit

An outbox stores messages to publish in the same transaction as the mutation. A publisher reads committed messages and forwards them to a broker or central audit store.

Thus, transient destination failures need not lose events: messages stay available for retry. However, retry mechanisms, backlog monitoring, capacity limits, and persistent-error handling are still required.

Outbox tables typically track delivery status, attempt counts, or cleanup TTLs. They do not implicitly replace policy-retained audit stores. If outbox rows are purged after delivery, canonical audits or required archives must remain intact where designed.

### 7.4. Recording denied attempts differs from committed changes

An `APPROVAL_DENIED` event may need to persist even when the business transaction rolls back. Writing it inside the rolled-back transaction loses it too.

A separate attempt-recording path with its own semantics is needed, such as an independent security event mechanism triggered after outcome determination. If that path lacks the same delivery guarantees as canonical audits, know its limits and monitor event loss accordingly.

Never open a secondary transaction claiming `ORDER_APPROVED` just so that record survives a rollback. Attempts and actual committed mutations must stay clearly separated.

## 8. Retries, concurrency, and historical ordering

### 8.1. One operation may have multiple attempts

Suppose an approval committed, yet the client lost the response and retried. The system may log two request receipts and one idempotency replay, while only one business approval decision exists if the operation did not execute again.

```text
Request A → operation X → approval commits → event E.
Response lost.
Request B → operation X → returns already-established result.
```

Never create a second independent event meaning "order approved again" simply because Request B arrived. To observe retries, use attempt events or event types accurately reflecting replay of an existing result.

Key-based idempotency does not replace state checks or business invariants. Two distinct keys must still never turn a fulfilled obligation into two valid charges.

### 8.2. Publishers can deliver the same event multiple times

A publisher may send successfully and crash before marking sent. Upon restart, it sends the same event again. Therefore, consumers must recognize already-processed events using stable identifiers or equivalent mechanisms.

If a consumer writes to a local store, marking processed and updating projections need proper atomicity; if those two steps are independent, mid-way failures can still drop or duplicate effects.

Do not label the whole pipeline "exactly once" merely because `eventId` exists. What must be proven is that redelivering the same event produces no extra mutation or canonical record mistaken for a new event.

### 8.3. Do not use timestamps as the sole ordering source

Clocks across machines can drift. Earlier events can arrive later due to queues or retries. Multiple events can share identical clock resolution.

Within a single aggregate, explicit versions or sequence numbers reconstruct transitions cleanly. Across multiple aggregates or services, add causal links and operation identifiers; do not deduce a strict global order solely by sorting timestamps.

If one aggregate mutation produces multiple events, define intra-mutation event ordering or interpretation rules. A unique constraint on `(aggregateId, aggregateVersion)` fits only if the model strictly defines one canonical event per version; it is not a universal rule.

Central audit stores may lag behind operational business state. During investigations, know publish lag, backlog counts, and the authoritative source to distinguish "not yet delivered" from "never recorded."

## 9. Tracing effects across multiple services and external systems

A local database transaction cannot span external payment providers. Therefore, there cannot be a single "payment succeeded" label for all stages.

An event sequence might consist of:

```text
PAYMENT_REQUESTED
→ PAYMENT_PROVIDER_REQUEST_SENT
→ PAYMENT_PROVIDER_CONFIRMED
→ ORDER_PAYMENT_RECORDED
```

If a provider request times out, the outcome may be unclear. The system may need states and events like `PAYMENT_RECONCILIATION_REQUIRED`, followed by querying or reconciling before concluding.

Events must accurately describe what the writer knows:

- `PAYMENT_REQUESTED` does not mean money was captured.
- A timeout does not prove the provider did not process it.
- A received callback does not prove the callback was valid or applied to order state.
- `ORDER_PAYMENT_RECORDED` reflects a local change; link it to the matching capture or verification evidence.

Connecting the chain may require identifiers for the payment obligation, attempt, scoped idempotency key, provider transaction reference, source event, and internal operation ID. Avoid overloading one field for different identifier types with distinct meanings.

Duplicate callbacks are normal in many delivery designs. Duplicate deliveries can be logged for operations, yet must never become a second capture or second state mutation. An event skipped as already processed must also be interpreted accurately rather than assumed to be an attack.

If a workflow uses compensating actions—such as refunding after failing to fulfill an order—history should retain both the original capture and the related refund. Compensation does not erase the fact that the original event occurred.

## 10. Protecting the audit data itself

### 10.1. Restricting updates and deletions

A common policy lets the application only append audit events, restricting updates or deletions to controlled administrative mechanisms. Review operations accounts, database accounts, replicas, and admin tools alike.

Merely naming a table `immutable_audit_log` does not create immutability. Constraints, access privileges, and storage mechanisms must enforce that objective.

For stronger protection, use independent replicas, tamper-resistant retention storage within configured scope, signatures, or hash chains. Evaluate measures against who can alter data, hold keys, or administer storage.

A hash chain does not automatically detect all tampering if the same actor can rewrite the entire chain and reference values. An external verification anchor or trust boundary is required. Signatures verify origin or integrity per the key model; they do not by themselves prove business content was validated properly.

### 10.2. Audits also contain sensitive business data

Before/after prices, limits, approval comments, or participant identities can be sensitive. History read permissions should be scoped by organization, object, and data type, rather than letting every support account view everything.

Audit exports, investigative queries, and privileged access also need appropriate trails. History-viewing APIs must prevent users from changing `aggregateId` to read another organization's changes.

### 10.3. Retention and readability are part of design

Retention periods depend on business needs and policies applicable to the system. Specify storage locations, recoverability, purging methods, and preserving links to referenced content or policies.

`schemaVersion` indicates which structure wrote a payload. When changing schemas, retain ability to read old records or perform controlled migrations; never reinterpret old history under new definitions without knowing the difference.

Timestamps should carry explicit time zones or UTC conventions. Local-time display can happen in the read layer while keeping raw values semantically uniform.

## 11. Using history to investigate a suspicious change

Suppose someone reports: "The order was approved for 1,000,000 VND yet paid for 900,000 VND." An investigation sequence could be:

1. Identify the exact organization, order, payment obligation, and content under review.
2. Fetch canonical order mutations, check versions, and locate the relevant history slice.
3. Locate the approval decision: approver, viewed content, amount, policy, and applied permissions.
4. Check price or quantity changes after that decision, along with approval invalidation.
5. Follow operation IDs and causal links to payment events.
6. Reconcile actual captures, retries, duplicate callbacks, and reconciliation status.
7. Check audit sources, publish lag, and any mutation paths that might lack coverage.

If version 14 invalidated the decision for content 7 and version 16 created a new decision for content 8, the difference may be a valid outcome. If payment proceeded under content 8 with no new decision, investigate an invariant violation.

Absence of a record on a dashboard is not enough to conclude an action did not occur. Projections may lag, filters may be wrong, or a write path may lack auditing. Conversely, a free-form log line claiming success does not prove committed state.

Investigation reports should separate confirmed facts, inferences based on links, and gaps lacking evidence. Strong traceability shrinks unknowns; it never authorizes filling in facts the system never recorded.

## 12. Testing traceability with realistic failure scenarios

Do not only test "was the logger called?" Verify relationships among business state, canonical trails, and event propagation.

| Scenario | How to trigger | Properties to verify |
| --- | --- | --- |
| Valid change | Approve with right actor, state, and revision | State commits and audit references exact content |
| Wrong permission | Attempt approval on out-of-scope order | No change; denial event is not marked success |
| Spoofed identity | Send different `actorId` or `approvedBy` in payload | Audit uses authoritative server identity |
| Price edit | Change total after approval under allowed policy | History contains edit and corresponding approval invalidation |
| Version conflict | Two operations race for the same order version | Only the truly committed change gets a canonical event |
| Audit insert fails | Force mandatory audit write to fail | Business mutation rolls back per atomic contract |
| Outbox insert fails | Force mandatory outbox write to fail | Mutation does not commit without mandatory message |
| Transaction rollback | Throw error after constructing event object in memory | No canonical event claiming change committed appears |
| Lost response | Commit then client resends same operation | One business change; attempts linked accurately |
| Duplicate event delivery | Publisher resends same `eventId` | Consumer creates no extra effect or misleading canonical event |
| Audit destination down | Stop consumer or receiving system | Local data and outbox preserve chosen guarantee; forwarding recovers |
| Crash after send | Publisher crashes before marking sent | Redelivery handled without losing links or duplicating meaning |
| Unclear external effect | Provider processes but response times out | History reflects unknown outcome and reconciliation steps, not false claims |
| Admin or batch paths | Edit same data via another tool | Still captures actor, scope, and trail per contract |
| Unauthorized audit read or edit | Use out-of-scope account | No disclosure or modification of out-of-scope history |
| Old historical data | Read old-schema events after upgrade | Still parsed accurately and referenced snapshots remain accessible |

Unit tests can verify event contents built from right state and actors. Integration tests are needed for rollback guarantees, conditional updates, identity constraints, and shared transactions. Publisher, consumer, and external-effect tests must observe retries, mid-flight failures, and post-recovery consistency.

When testing asynchronously, use proper completion-wait conditions or observation timeouts. Checking too early and concluding missing events confuses lag with data loss; waiting forever hides stalled pipelines.

Beyond tests, track operational signals such as backlog count, oldest message age, schema-rejected events, audit write errors, and version gaps needing explanation. Gap detection must follow the model's real versioning rules, since not every version number necessarily produces a single uniform audit event type.

## 13. Applying traceability when designing a data-mutating feature

For sensitive features like editing prices, approving, adjusting limits, or confirming payments, follow this sequence:

1. **Select changes requiring mandatory traceability:** name assets, rules, and all write paths in scope.
2. **Define event semantics:** what counts as an attempt, a committed change, and an unconfirmed external effect?
3. **Establish authoritative actors:** initiator, executing service, and delegation relationships if any.
4. **Bind versions and content:** know which revision a decision applies to, and which fields must be stored to explain changes.
5. **Choose persistence guarantees:** transactions for mandatory mutations and audits, outboxes for propagation, and matching deduplication.
6. **Cover retries and concurrency:** keep operation IDs stable, distinguishing request attempts from business events.
7. **Protect and maintain history:** enforce permissions, limit edits/deletes, manage schemas, retention, and reference resolution.
8. **Test mid-step failures:** prove not only happy paths, but also that rollbacks, timeouts, and retries never lose trails or create false evidence.

A concrete requirement might be:

> Every committed approval decision must have a canonical audit bound to the actor, organization, content revision, amount, and relevant policy. The audit record and state change commit atomically. Retries of the same operation create no new decision; every event forwarding preserves the identifier so redeliveries are recognizable.

Traceability adds value when actual changes connect reliably to actors, causes, content, and outcomes. Business guards prevent abuse; properly designed history proves what happened, detects divergence, and supports evidence-based incident response.
