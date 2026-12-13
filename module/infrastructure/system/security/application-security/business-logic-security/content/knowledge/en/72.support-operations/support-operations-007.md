# Support operation audit — Auditing Support Operations

## 1. Why Do Support Operations Need a Business Trail?

Support staff can often perform tasks customers cannot do themselves: viewing restricted info, proposing refunds, initiating account recovery, or transferring cases to specialized teams. An operation using a well-formed API and a logged-in account can still violate business rules.

For example, a staff member authorized to claim cases is not allowed to self-approve a refund request they created. If logs only record `POST /refunds → 200`, investigators cannot tell which request was approved, who approved it, or whether the amount at execution time still matched the approved amount.

**Support operation audit** is a structured trail to reconstruct support operations and the basis for executing them. A useful record must link the actual principal, affected object, action, authorization decision, outcome, and committed mutation.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, in the **Support Operations** chapter. The content focuses on business invariants, state machines, object-level authorization, transactions, idempotency, and testing logic-abuse scenarios in support workflows.

After this lesson, you should be able to:

- Design audit events capable of answering who did what, on which object, and under what authority.
- Distinguish request intake, internal commit of mutations, and confirmation of external system effects.
- Bind audits to transactions, prevent false success recording, and prevent duplicating outcomes on retries.
- Protect audit data from unauthorized access, modification, and sensitive data leaks.
- Use event chains to investigate bypassed approvals, modified parameters, cross-tenant actions, and support-privilege abuse.

Field names, event names, and policies in this lesson are illustrative designs and should be adapted to actual business needs.

## 2. Distinguishing Audits from Other Log Types

| Data Type | Primary Question | Example |
| --- | --- | --- |
| Application log | Which component is failing? | Connection errors, exceptions, processing latency |
| Access log | Which requests passed through an entry point? | Route, HTTP method, response code |
| Security event | Are there suspicious access or action signals? | Denied due to wrong tenant, expired emergency grant |
| Business audit event | What change did business rules allow and how far has it taken effect? | Refund request accepted after approval |

One request can emit multiple data types, but they have different lifecycles and access controls. Never use a free-form log line as the sole evidence for a sensitive action.

Audits aid detection, accountability, and investigation. Preventing wrong actions still belongs to authorization checks, business conditions, state machines, and transaction constraints. Logging an over-limit refund does not make that refund valid.

Classify operations to determine required logging detail:

- **Sensitive reads:** viewing restricted data, opening data exports, accessing content with emergency privileges.
- **Accountability changes:** claiming cases, transferring handlers, changing queues, reopening or closing cases.
- **Business mutations:** creating refund requests, proposing info edits, executing recovery actions.
- **Approvals and exceptions:** granting/revoking approvals, using temporary grants, accepting a policy exception.
- **Audit administration:** searching, exporting, modifying retention configuration, or changing audit system access.

For read actions, pin down the recording point: when the system granted access, started streaming data, or received download confirmation. These milestones do not prove the user actually read or retained the content. Do not name an event `CUSTOMER_DATA_READ` if it merely reflects request intake before fetching data.

## 3. Audit Invariants

An audit invariant must translate into a verifiable condition rather than just a vague requirement to "have logs."

| Code | Invariant | Bug to Prevent |
| --- | --- | --- |
| A1 | Actor identity comes from trusted authentication context | Client sends a supervisor's `actorId` in JSON |
| A2 | Event binds to the exact tenant and authorized object | Audit carries tenant from header while mutation happens in another tenant |
| A3 | Committed sensitive mutations have a corresponding mandatory audit event | Entity updated, then process crashed before logging |
| A4 | No commit-confirmation event exists for a rolled-back transaction | Logging "success" before the database commits |
| A5 | Retries of the same command create neither extra mutations nor evidence of a non-existent execution | Two refund-success events for one actual effect |
| A6 | Audits link to authorization decisions, approvals, and execution parameters | Logging only role name without knowing which approval applied to which request |
| A7 | No secrets or data beyond audit necessity are leaked | Copying tokens, chat transcripts, and payment details into logs |
| A8 | Audited actors cannot freely edit or delete their own trails | Application account has full privileges on the audit store |
| A9 | Outcomes reflect the exact scope of available evidence | Logging refund succeeded when the command was only queued |

An event's existence does not prove the system executed controls properly. In particular, audits emitted by the same application code can be impacted by bugs or application compromise. Combine access controls, data constraints, and independent reconciliation sources for high-risk actions.

## 4. Designing Investigable Events

### 4.1. Key Field Groups

| Group | Illustrative Fields | Meaning |
| --- | --- | --- |
| Identity | `eventId`, `schemaVersion`, `eventType` | Deduplication, schema interpretation, and event type |
| Scope | `tenantId`, `caseId`, `resourceType`, `resourceId` | Defines data boundaries and affected object |
| Principal | `authenticatedActorId`, `executionServiceId`, `onBehalfOfCustomerId` | Separates initiator, executing service, and related customer |
| Decision | `authorizationDecisionId`, `policyVersion`, `approvalId`, `grantId` | Links authorization basis and exceptions used |
| Change | `previousVersion`, `newVersion`, `changeSummary` | Reconstructs transitions on the specific object |
| Causality | `operationId`, `correlationId`, `causationEventId` | Links stages and participating components |
| Outcome | `outcome`, `reasonCode`, `failureCategory` | Distinguishes denied, locally committed, and confirmed effect |
| Time | `occurredAt`, `recordedAt`, `ingestedAt` | Distinguishes occurrence, local persistence, and central ingestion |

`onBehalfOfCustomerId` describes the associated customer; it does not turn support staff into the customer in the permission model. If impersonation exists, store the authenticated staff identity, effective identity, and authorizing grant; never replace all actor fields with the customer ID.

Identifiers have distinct roles:

- `eventId` identifies one event; resending the same event must keep the same ID.
- `operationId` identifies one server-accepted business command and links stages of that command.
- `correlationId` aids tracing a processing chain; it is neither authorization proof nor a deduplication key.
- Client idempotency keys identify retries of the same intent within a defined scope; store a reference to the idempotency record rather than copying raw keys into every log.
- Versions belong to the mutated object, not a global sequence across the entire system.

### 4.2. Example: Accepting a Refund Request

The following event describes that the system committed a refund request awaiting execution. It does not confirm the money has been refunded at the payment provider.

```json
{
  "eventId": "evt-6107",
  "schemaVersion": 1,
  "eventType": "SUPPORT_REFUND_REQUEST_ACCEPTED",
  "tenantId": "tenant-01",
  "caseId": "case-204",
  "resourceType": "refund_request",
  "resourceId": "refund-91",
  "authenticatedActorId": "agent-lan",
  "executionServiceId": "support-api",
  "onBehalfOfCustomerId": "customer-81",
  "authorizationDecisionId": "decision-330",
  "policyVersion": "support-refund-v4",
  "approvalId": "approval-52",
  "previousVersion": 0,
  "newVersion": 1,
  "changeSummary": {
    "fromState": null,
    "toState": "PENDING_EXECUTION",
    "amount": "500000",
    "currency": "VND",
    "orderId": "order-310"
  },
  "operationId": "operation-4807",
  "correlationId": "request-9207",
  "outcome": "LOCAL_COMMITTED",
  "reasonCode": "APPROVED_REFUND",
  "occurredAt": "2026-11-22T04:10:00Z",
  "recordedAt": "2026-11-22T04:10:00Z"
}
```

In this example, `previousVersion = 0` is the creation convention for the `refund_request` object. It is not the support case's version. Amounts use exact decimal strings; business logic must validate currency and consistent amount representation across both approval and execution.

`approvalId` must point to an approval matching the exact request, parameters, and still valid at the defined authorization boundary. Merely placing an arbitrary approval ID into an event does not prove the approval was verified.

`reasonCode` aids categorization, while free-text explanations are only bounded supplementary info. A reason of "customer requested" does not grant refund authority. Avoid putting conversation contents or customer verification secrets into explanations.

## 5. Binding Audits to Business Transactions

### 5.1. Local Write and Forwarding Model

If business state updates first and network logging happens afterward, the process can crash between the two steps. If logging succeeds first and the update follows, the transaction can roll back while the audit already reported success.

A common design writes the business mutation, local audit, outbox, and command result in the same database transaction:

```mermaid
flowchart LR
    A["Authenticated support command"] --> B["Check permissions and invariants"]
    B --> C["Single transaction: business + audit + outbox + command result"]
    C --> D["Commit"]
    D --> E["Response to client"]
    D --> F["Worker reads outbox"]
    F --> G["Central audit store"]
    F --> H["Related business consumers"]
```

The local audit is the durable record of committed mutations. The central store serves queries, reconciliation, and anomaly detection. Forwarding latency to the central store does not mean the original trail may exist only in memory.

### 5.2. Pseudocode for Handling a Sensitive Command

The Java-like pseudocode below illustrates control ordering. Function names describe responsibilities, not a library or directly compilable code.

```java
RefundReceipt acceptRefund(Principal actor, AcceptRefundCommand cmd) {
    Tenant tenant = tenantAccess.requireAuthorizedTenant(actor, cmd.tenantId());
    validateRequest(cmd);

    return transaction.execute(() -> {
        SupportCase supportCase = cases.lockByTenantAndId(tenant.id(), cmd.caseId());
        policy.requireVisible(actor, supportCase);

        CommandEntry command = idempotency.reserveOrLoad(
            tenant.id(), actor.id(), "ACCEPT_REFUND", supportCase.id(),
            cmd.idempotencyKey(), canonicalFingerprint(cmd)
        );
        if (command.isCompleted()) {
            policy.requireCanReadReceipt(actor, supportCase, command);
            return command.savedReceipt();
        }

        RefundProposal proposal = proposals.lockByTenantAndId(
            tenant.id(), cmd.proposalId()
        );
        proposal.requireCase(supportCase.id());
        proposal.requireVersion(cmd.expectedProposalVersion());
        proposal.requireApprovedAndUnconsumed();

        AuthorizationDecision decision = policy.requireCanExecute(
            actor, supportCase, proposal
        );
        approvals.requireValidForExactProposal(proposal, decision);
        refundLimits.reserveWithinTransaction(proposal);

        RefundRequest pending = refundRequests.createPendingFor(proposal);
        proposal.markConsumedBy(pending.id());
        proposals.saveWithVersionCheck(proposal);

        AuditEvent accepted = auditFactory.refundAccepted(
            actor, decision, supportCase, pending, command.operationId()
        );
        auditRepository.append(accepted);
        outbox.append(accepted);
        outbox.append(RefundExecutionRequested.from(pending, accepted.eventId()));

        RefundReceipt receipt = RefundReceipt.pending(pending, command.operationId());
        idempotency.complete(command, receipt);
        return receipt;
    });
}
```

Key conditions behind the illustrative functions:

- Authorization must check exact tenant, case, proposal, state, and actor relationship at the command-acceptance boundary.
- Approvals must match proposer, approver, parameters, and expiration; the proposer–approver separation rule still applies when case ownership changes.
- Proposal locks/versions, limit reservations, and a uniqueness constraint between the proposal and execution command must prevent two commands with different idempotency keys from consuming the same approval.
- Total refundable amount must be protected by an appropriate concurrency mechanism on the related order/payment. Audits do not replace this check.
- All repositories inside the transaction must participate in the actual transaction. An audit write over a separate auto-commit connection lacks the same atomicity guarantee.

Events with `outcome = LOCAL_COMMITTED` become observable records only after commit. If writing the audit, outbox, or idempotency result fails, the transaction rolls back and the API must not return a success receipt.

For sensitive operations, policy on mandatory audit write failure must be clear: deny execution or accept only after a designed equivalent durable trail exists. Never silently drop audit writes just to let the API return success.

### 5.3. Auditing Denials

Denied attempts typically produce no business mutation. Writing a denial event inside the main transaction that then rolls back would lose that trail.

Security events can be emitted via an independent write path with resource bounds and failure monitoring. These events record `DENIED` or `VALIDATION_REJECTED`, never masquerading as committed mutations. For out-of-scope cases, avoid loading extra sensitive data solely to enrich events.

Denial logging failures must never turn a denial decision into an allowance. If sampling or aggregating large probing bursts is needed to protect infrastructure, distinguish that policy from the requirement to persist all committed sensitive mutations completely.

## 6. Retries, Outboxes, and External Effects

### 6.1. Distinguishing Stages of an Operation

An operation involving external services typically has multiple steps:

| Milestone | Event Example | What Is Known |
| --- | --- | --- |
| Request denied | `SUPPORT_REFUND_REQUEST_DENIED` | Command rejected because conditions were not met |
| Local transaction commits | `SUPPORT_REFUND_REQUEST_ACCEPTED` | Durable request exists awaiting execution |
| Command sent externally | `REFUND_DISPATCH_ATTEMPTED` | Dispatch attempted; not certain provider executed |
| Effect confirmed | `PAYMENT_REFUND_CONFIRMED` | Verified outcome from authoritative source |
| Failure or reconciliation needed | `PAYMENT_REFUND_FAILED`, `REFUND_RECONCILIATION_REQUIRED` | Confirmed error or inconclusive state |

If the external service times out, the outcome may be unknown rather than definitely failed. Record `UNKNOWN` or an appropriate awaiting-reconciliation state, retain the command reference, and verify before making a new attempt.

When a verified outcome arrives, update internal state and write the confirmation event in a separate transaction. Confirmation events link back to `operationId` and their causation event. Do not edit the "accepted" event into "refunded"; keep both to preserve the timeline.

If the provider executed but the internal result-recording transaction fails, the external effect cannot be rolled back via a database rollback. Retry recording or reconcile using the existing business identifier. A compensating action, if permitted, is a new operation with its own permissions and audit.

### 6.2. Deduplication at Every Boundary

API idempotency needs clear scope, such as `(tenantId, actorId, commandType, caseId, key)`, plus a canonicalized content fingerprint. Same key and content return the stored receipt if the caller still has view permissions. Same key with different content must be rejected.

A retry may emit an additional access log or security event for the access attempt. It must not emit another event asserting a new business execution if it is only replaying the prior operation's outcome.

Outboxes and consumers need separate mechanisms as well:

- Relays may re-deliver the same event; keep the same `eventId` so the destination store deduplicates.
- Consumers should store processed event IDs in the same transaction as their local mutations, when architecture permits.
- Provider-bound commands need business/provider deduplication identifiers and reconciliation flows for unknown outcomes.
- Never use `correlationId` as a unique constraint: one chain can contain multiple valid events.
- A unique constraint on `eventId` blocks duplicate copies of the same ID only; it does not detect two events with different IDs describing a duplicated execution caused by a business bug.

One cannot infer "exactly-once execution across all systems" simply by adding an outbox. Deduplication, state, and recovery must be designed at each boundary.

## 7. Data Minimization and Controlling Audit Readers

### 7.1. Recording Enough to Investigate Without Copying All Data

Prefer an allowlist of fields to log rather than serializing full requests, responses, or entities. Full before/after snapshots easily pull in newly added secret fields later on.

| Data Group | Illustrative Handling |
| --- | --- |
| Passwords, access tokens, refresh tokens, session cookies | Do not write to audit |
| Verification codes, recovery codes, authentication secrets | Do not log values; log only verification step type and outcome per policy |
| Payment data | Use authorized references and minimal metadata; do not copy confidential data |
| Email, phone number, address | Use object IDs or masked forms if sufficient for investigation |
| Chat contents / attachments | Store references and change type; raw content stays in separate access-controlled store |
| Amount / approval changes | Record parameters needed for reconciliation, with matching restricted read access |
| Free-text reasons | Bound length, safe formatting, and strip disallowed data |

Hashing sensitive data does not automatically make it safe. Low-domain values like phone numbers or short codes can be brute-forced. If matching is needed without storing raw values, design proper references or protections; do not assume every hash is anonymous data.

Untrusted data must be contextually encoded on display. Structured JSON events can still carry injected newlines or malicious HTML if viewers render them unsafely.

### 7.2. Authorizing Search and Data Exports

Permission to view a case does not necessarily allow reading all audits of that case, as audits may contain investigation, personnel, or other internal-scope info. Conversely, investigation access in tenant A does not permit querying tenant B.

Enforce tenant and scope controls at the query layer, pagination, detail views, exports, and export downloads. Do not merely filter in the UI or protect only the list endpoint. Caches and search indices must maintain corresponding boundaries as well.

Privileged searches, bulk exports, permission changes, and audit configuration edits require separate administrative trails. Routine support queries must never silently become a channel to dump the entire audit store.

## 8. Protecting Integrity and Timestamps of Evidence

### 8.1. Append-Only Is a Set of Controls

The application account can be granted append privileges on events while restricting updates/deletes. Investigation read accounts and storage admin accounts have separate scopes. Privileged admin paths must be monitored and reconciled outside application flows.

Storage configurations, backups, retention policies, and appropriate retention locks can strengthen evidence protection. Retention periods must stem from purpose, data type, organizational policy, and applicable requirements; never pick one fixed number for every system.

When evidence must be preserved for an investigation, a deletion-hold procedure is needed for the affected scope. Purging expired data must also be controlled rather than letting any support agent delete inconvenient events.

### 8.2. Hash Chains and Signatures Have Limits

A hash chain can link the current event's hash to the previous hash. Stable verification requires canonical data serialization, algorithm identifiers, per-stream ordering, and schema versioning.

A hash chain stored inside the same database controlled by a data tamperer is insufficient against rewriting the entire chain. Tail truncation can also be hard to detect without an independent reference point. External protected checkpoints, signatures with separately managed keys, and periodic checks can improve tamper detection.

Hashes or signatures prove data has not changed under assumptions of key and checkpoint protection; they do not prove the initial content was true or that the initial authorization decision was valid.

### 8.3. Do Not Use Timestamps as Absolute Ordering

Store normalized timestamps, typically in UTC, and monitor clock drift. An event arriving late at a central store did not necessarily occur later than an event that arrived earlier.

Use object versions to establish mutation ordering for that specific object, and causality links to connect steps. Two different objects can mutate concurrently; do not try to establish a single business ordering solely via `ORDER BY occurredAt`.

## 9. Reconstructing a Support Operation

### 9.1. Investigating from the Operation Rather Than One Log Line

When an erroneous action is suspected, first determine the tenant, case, and authorized investigation scope. Then gather the related chain by `operationId`, business objects, and causal links.

A useful sequence:

1. **Identify the actual actor:** which account authenticated, which service executed, and whether impersonation or emergency grants were used.
2. **Cross-check object relationships:** did the case, customer, order, proposal, and execution request share valid scope?
3. **Reconstruct state:** before/after versions and states of each object; do not take current owner to infer the owner at the past time.
4. **Verify basis:** authorization decision, policy version, approval, expiration, and bound parameters.
5. **Find actual outcome:** which transaction committed, which commands were merely sent, whether external confirmation exists or reconciliation is still required.
6. **Look for bypass paths:** admin endpoints, bulk APIs, background jobs, ops scripts, or direct changes outside normal flows.
7. **Preserve evidence:** retain source references, export scope, collection time, and integrity checks per authorized procedures.

Current role lists or current owners are insufficient to conclude past permissions. Decision evidence and policy metadata must be stored in enough detail to explain events while still bounding sensitive data.

An event self-reporting `policyVersion = v4` is only a clue without a way to cross-check the actual policy configuration used. Likewise, a missing event does not automatically prove an action never happened: unmonitored write paths, sync failures, or incomplete query scopes may exist.

### 9.2. Example Timelines to Distinguish

Suppose proposal `proposal-91` was approved for 500,000 VND on a specific order. The milestones below illustrate how to read evidence:

| Illustrative Time | Event | Interpretation |
| --- | --- | --- |
| 09:00 | Minh approves proposal version 3 | Approval exists for that exact version's content |
| 09:02 | Lan tries sending 700,000 VND using the old approval; rejected | Parameter-tampering attempt occurred; no successful business mutation |
| 09:03 | Valid command for 500,000 VND creates `refund-91`, accepted audit, and outbox in one commit | System accepted the request; funds not necessarily refunded yet |
| 09:03 | Client loses response and retries with same key/content | Returns cached receipt; no second accepted event emitted |
| 09:04 | Worker sends command, provider times out | Outcome undetermined; do not conclude funds were not refunded |
| 09:06 | Reconciliation via original reference confirms 500,000 VND refunded | Records confirmed state and new event linked to old operation |

Counting HTTP `200`s alone could miscount the retry as a second refund. Reading only the 09:03 event could report success too early. Reading only the final state could miss the 09:02 amount-tampering attempt.

For separation-of-duties rules, match proposal initiator against approver by real identity. Transferring case ownership does not change the initiator. If emergency privileges were used, check the action type and grant scope, not merely whether a grant existed.

### 9.3. Controlled Timeline Querying

The SQL example below assumes the audit store has columns corresponding to event fields. This is an illustrative query; query permissions must be checked beforehand and scoped by tenant at the data layer.

```sql
SELECT event_id,
       occurred_at,
       recorded_at,
       event_type,
       authenticated_actor_id,
       operation_id,
       resource_type,
       resource_id,
       previous_version,
       new_version,
       outcome,
       approval_id
FROM support_audit_event
WHERE tenant_id = :authorized_tenant_id
  AND case_id = :case_id
ORDER BY occurred_at, event_id;
```

This ordering only aids display. For mutations on the same object, use versions to determine order; across stages on different objects, use causal links and operation states. Using `eventId` as a display tie-breaker carries no temporal or commit-order meaning.

Create appropriate indices for investigation paths such as `(tenant_id, case_id, occurred_at)` and `(tenant_id, operation_id)`. Apply the same authorization to search results, detail pages, and exports; an event being indexed does not mean everyone is permitted to read it.

## 10. Testing Attack Scenarios and System Failures

The scenarios below guide audit testing during implementation. Pre-determine expected states and event counts for each operation type, then inspect actual post-transaction data.

| Scenario | What to Verify |
| --- | --- |
| Client sends fake `authenticatedActorId` or role in body | Audit actor still comes from trusted context; forged data grants no permissions |
| Staff guesses `caseId` of another tenant | Cannot act; security event does not leak out-of-scope case details |
| Using impersonation privileges | Actual staff member, effective identity, and corresponding grant remain traceable |
| Transferring owner to self-approve own proposal | Separation-of-duties blocks; audit retains original initiator |
| Altering amount, currency, or target after approval | Old approval cannot be misused out of scope; denial carries appropriate reason code |
| Mutating business state then failing internal audit write | Transaction rolls back; no success state or commit-confirmation event exists |
| Writing audit then failing before commit | In-transaction event does not exist as success proof after rollback |
| Denial triggers transaction rollback | Mandatory denial trail is not lost due to wrongly sharing business transaction |
| Process crashes after commit, before response | Retry finds cached receipt; business state and audit remain consistent |
| Two concurrent requests with same idempotency key | Only one operation takes effect; success audit is not duplicated |
| Two different keys trying to consume same proposal/approval | Business constraints prevent double consumption; do not rely solely on client keys |
| Reuse key while changing payload | Rejected per contract; does not replay result as if new payload executed |
| Relay delivers same event twice | Audit store/consumer deduplicates by event ID, never counting as two executions |
| Provider executes, but connection times out | State remains pending verification; does not auto-create new command risking duplicate effect |
| External confirmation arrives, then internal DB write fails | Can retry recording/reconciliation from original ID; recoverability preserved |
| Submitting reasons with newlines, HTML, or very long strings | Event stays structured, resource-bounded, and safely rendered; no forged events |
| New secret field added to entity/request | Allowlist-based audit serializer does not automatically log the new field |
| User searches, loads details, or exports another tenant's audits | All read paths deny according to scope |
| App account attempts to edit/delete audits | Blocked by permission model; admin actions carry separate trail |
| Out-of-order event arrival or clock skew | Investigation tools do not infer business order solely from ingestion time |
| Using bulk APIs, background jobs, or admin endpoints | Sensitive mutations still record audits, service actors, and clear basis |
| Central audit store outage | Local records/outbox remain durable; backlog is detected and recoverable |

Transaction and concurrency tests should run against the target database engine used in deployment. Use barriers or synchronization points to make requests genuinely overlap; sequential calls or mocked repositories do not prove atomicity or lock contention behavior.

Inject faults at boundaries: before entity write, after entity write, after audit write, before commit, after commit, and after provider side effects. After each attempt, cross-check business state, version, audits, outbox, idempotency records, and verifiable external outcomes.

These are necessary tests for command-executing products. Pseudocode and events in this lesson describe a design, not proof that a system has passed these tests.

## 11. Monitoring Completeness and Audit Pipeline Recovery

An audit system must detect both abuse signals and failures of the recording pipeline itself.

Useful signals include:

- Sensitive mutations referencing an operation yet missing the corresponding mandatory commit event.
- Events reporting mutations that fail to reconcile with matching business history/versions.
- Rising audit write failure rates, outbox backlogs, unsent event age, and retry counts.
- Discrepancies between committed source events and valid deduplicated received events.
- Repeated denials for wrong tenant, mismatched approvals, or keys reused with differing payloads.
- Anomalous emergency accesses, bulk searches, exports, or audit configuration changes.
- Operations lingering in unknown state too long and external confirmations not yet recorded internally.

Reconcile by scope, event type, and allowed latency; do not compare raw row counts across tables as if each operation emits exactly one event. One operation can have multiple valid stages, while a replay-only retry might emit no new business event.

If the same buggy code creates both erroneous mutations and erroneous audits, event counts might still appear normal. For high-risk flows, add cross-checks against approval history, payment state, database controls, or other authoritative sources per architecture.

When data gaps are detected:

1. Identify affected time window, tenant, and operation types; do not assume all operations were safe or all failed.
2. Preserve remaining durable sources, such as local audits, outboxes, object histories, and provider references.
3. Recover forwarding using the same `eventId` for intact events, avoiding creating duplicates with new IDs.
4. For reconstructed data, explicitly tag source and reconstruction time; never pretend the event was recorded at the original time.
5. Re-verify access permissions, completeness, and status of operations needing reconciliation before closing handling.

Retention for events, outboxes, and idempotency records must align with retry, recovery, and investigation windows. Never delete recovery sources merely because a consumer acknowledged receipt transiently without durable persistence per its contract.

## 12. Pre-Implementation Design Checklist

- Every operation type clearly defines the actual actor, object, and outcome stages.
- Permissions by tenant, case, and related resources are checked at appropriate business boundaries.
- Approvals bind exact parameters, initiator, and version; changing owner does not obscure separation-of-duties rules.
- Sensitive mutations, mandatory audits, outboxes, and idempotency outcomes share consistent commit/rollback semantics.
- Retries, duplicate event deliveries, and external effects have dedicated deduplication constraints and reconciliation workflows.
- Audit data uses allowlists, avoids secrets, and enforces appropriate search/export authorization.
- Tamper-resistance, retention, backup, and integrity-checking models have clearly assigned owners.
- Fault, concurrency, and admin-path tests exist; evidence-gap monitoring and recovery capabilities are in place.

A useful audit trail connects decisions to changes that actually took effect. Quality stems from accurate event semantics, transaction boundaries, and reconcilability—not merely the volume of logs stored.
