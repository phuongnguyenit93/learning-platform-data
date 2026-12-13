# Business reason recording

## 1. Why does audit need to record reasons?

In the **Auditability** chapter, business reason recording helps explain a decision: why an operation was requested, what basis the system used to allow or deny it, who is accountable, and what change that decision caused. A line like `refund updated by user-17` shows that a change occurred, but it is not enough to assess whether that change complied with business rules.

For business logic security, the questions that need answers are typically:

- Was the refund performed because the customer returned an item or because a staff member wanted to exceed a limit?
- Was the price modified according to an approved policy or according to a value sent by the client?
- Did the approval apply to the exact order, amount, and current request version?
- Are two records two separate decisions or a single request resent?
- During a later investigation, can what the user declared be distinguished from what the system verified?

**A business reason is data that explains a decision; it does not grant permission by itself and does not replace business rule checks.** Someone who is not authorized to issue a refund must still be denied even if they enter a very convincing reason.

After this lesson, learners should know how to design structured reason data, bind reasons to specific objects and decisions, store them consistently with business changes, and use that trail to test abuse scenarios.

## 2. Distinguishing declared reason, decision basis, and outcome

The following three types of information are often mixed into a single `reason` field:

| Component | Question answered | Example | Trust level to represent |
| --- | --- | --- | --- |
| Reason declared by requester | Why does that person say the operation is needed? | `DAMAGED_ITEM`, product reported damaged | A claim; does not by itself prove the fact |
| Basis used by the system | Which data, permissions, and policies did the system rely on? | Confirmed return case; approval applies to version 3 | Data verified through a specific process |
| Decision outcome | Did the system accept, deny, or only queue it for processing? | Refund limit reserved; money payout not yet confirmed | Must accurately reflect the outcome at the recorded stage |

A value of `CUSTOMER_REQUEST` does not prove the customer actually requested it. An `approval_id` reference is likewise insufficient if the approval belongs to another order, was revoked, or only approved a lower amount.

Similarly, "sent to payment gateway" does not mean "customer received the money." The record must clearly state whether it describes receiving a request, reserving a limit, submitting a transaction, or confirming an external outcome.

### 2.1. Running example: refund with approval

Suppose an e-commerce system has the following illustrative rules:

1. Staff may only submit refund requests for orders belonging to their tenant and work scope.
2. The refund amount must be greater than 0 and not exceed the remaining refundable amount. Pending requests with reservations also count toward the limit.
3. Refunds of **200,000 VND or more** require approval from someone with appropriate authority; the requester must not self-approve.
4. Approval is bound to the exact order, amount, currency, reason, relevant evidence, and request version. Modifying material content must invalidate the old approval.
5. Each intent to submit a refund is processed according to a clear idempotency contract.

These values are hypothetical example policies, not universal limits applicable to every product.

For a refund request of **450,000 VND** with reason code `DAMAGED_ITEM`, the system must store both this declaration and the verification results of the return case and approval. If a staff account also sends `approved=true` or `reason=MANAGER_OVERRIDE`, the server must not use those fields to skip checks.

## 3. Designing the data contract for reasons

### 3.1. Use reason codes with stable meanings

Reason codes support aggregation and rule enforcement; supplemental explanations provide context. A basic structure might look like:

```json
{
  "reason_code": "DAMAGED_ITEM",
  "reason_catalog_version": "refund-reasons-v3",
  "reason_detail": "Return case confirmed the product was cracked upon intake.",
  "evidence_refs": [
    { "type": "RETURN_CASE", "id": "RET-204", "version": 2 }
  ]
}
```

A reason catalog should be scoped to a specific action. The code `DAMAGED_ITEM` may fit refunds, but not unlocking an administrator account. Preserve the interpretation of a code at the time the event occurred; do not reuse an old code for a completely different meaning.

When changing the catalog, the system must define how in-flight requests are handled: keep the old interpretation, migrate per defined rules, or require re-review. Never silently reinterpret historical records under a new catalog.

### 3.2. Free text must not become an override password

Reasons such as "urgent," "manager asked," "test," or "exception handling" are insufficient grounds for sensitive operations. If `OTHER` is allowed, require a description and a separate approval route instead of turning it into an escape hatch from all checks.

Length limits, format constraints, and required fields help maintain data quality. However, a sufficiently long string can still be completely meaningless. A reason cannot be proven valid solely via a regular expression or a minimum character count.

For workflows with valid exceptions, explicitly model the exception action, usage permissions, limits, approval conditions, and validity period. Typing a keyword into a description box must never activate exception privileges.

### 3.3. Determine the source of each field

| Field | Appropriate source | Critical check |
| --- | --- | --- |
| `reason_code`, `reason_detail` | Requester or an identified automated rule | Valid for the action; explicitly record the declared source |
| `actor_id`, `tenant_id` | Authenticated identity context | Never take directly from the request body and trust it |
| `approved_by`, `approval_id` | Approval record looked up by the server | Correct target, version, scope, and still valid |
| `policy_version`, `decision_code` | Server-side policy evaluation component | Reflects the rules actually applied |
| Price, maximum amount, prior state | Server-side business data | Never use a client-supplied snapshot as truth |
| `evidence_refs` | Received reference resolved on the server | Correct tenant, related object, version, and usage permission |
| Recording timestamp | System clock | Distinguish from timestamps reported by the user's device |

Evidence may contain external claims. Distinguish "the server verified the user is allowed to reference this case" from "the contents of the case have been verified as true." Those two levels of verification carry different meanings.

Do not accept an arbitrary URL and have the server fetch its content as evidence. Use an internal record repository with clear IDs, access controls, and intake workflows.

## 4. Binding reasons to the right decision and version

A reason useful for auditing must be anchored to a well-defined dataset:

```text
Action + target + version + critical parameters
+ reason + evidence + policy + accountable actor
```

If only `order_id` and a descriptive sentence are stored, investigators may not know which of three consecutive price changes that sentence explains.

### 4.1. Approval must cover the approved content

Suppose a manager approves a refund of 100,000 VND for missing items. Afterward, a staff member edits it to 450,000 VND with the reason "damaged product." The old approval must not remain valid merely because `refund_request_id` stayed the same.

One design approach is storing the request version and a fingerprint of the content requiring approval. The fingerprint is computed from a canonical representation of critical fields, such as:

```text
order_id, amount_minor, currency, reason_code,
reason_detail, evidence_versions, refund_request_version
```

If the product includes additional decision-affecting fields, such as a payout account, those fields must also fall within the approval scope. Canonicalization rules must be consistent; do not hash arbitrary JSON where field ordering or number formatting can vary.

A fingerprint only helps detect that content changed. It does not prove the approver had authority, does not replace revocation checks, and does not by itself defend against an attacker modifying both the data and the hash in the same data store.

### 4.2. Capture enough data to explain history

You can store the policy code and version, request version, check outcomes, key before/after values, and references to versioned evidence. Where needed, store a short approved description per the system's data policy.

Storing only the ID of a record that can be arbitrarily edited or deleted makes reconstructing decisions difficult. Conversely, copying the entire order, customer details, and attachments into every audit record creates unnecessary duplication of sensitive data. Select the minimal set of information sufficient to explain the decision.

If evidence has a shorter retention period than the audit record, determine in advance what can still be verified after that period expires. Never promise full reconstruction once source documents have been deleted.

## 5. A structured audit record

The example below describes **reserving the refund limit and transitioning the request to awaiting submission**. It does not assert that the payment gateway has completed the refund.

```json
{
  "event_id": "evt-7d2f",
  "schema_version": 1,
  "occurred_at": "2026-11-22T03:15:24Z",
  "recorded_at": "2026-11-22T03:15:24Z",
  "tenant_id": "tenant-08",
  "action": "REFUND_RESERVE",
  "target": {
    "type": "REFUND_REQUEST",
    "id": "RFD-42",
    "version_before": 3,
    "version_after": 4,
    "order_id": "ORD-105"
  },
  "actor": {
    "initiated_by": "user-cs-17",
    "executed_by": "service-refunds"
  },
  "reason": {
    "source": "STAFF_DECLARED",
    "code": "DAMAGED_ITEM",
    "catalog_version": "refund-reasons-v3",
    "detail": "Return case confirmed the product was cracked upon intake.",
    "evidence_refs": [
      { "type": "RETURN_CASE", "id": "RET-204", "version": 2 }
    ]
  },
  "decision": {
    "outcome": "COMMITTED",
    "code": "REFUND_RESERVATION_ACCEPTED",
    "policy_version": "refund-policy-v5",
    "approval_id": "APR-19",
    "approved_by": "user-manager-53",
    "approved_request_version": 3
  },
  "change": {
    "state_before": "APPROVED",
    "state_after": "SUBMISSION_PENDING",
    "amount_minor": 450000,
    "currency": "VND",
    "remaining_refundable_minor_before": 700000,
    "remaining_refundable_minor_after": 250000
  },
  "correlation_id": "corr-f91a",
  "idempotency_record_id": "idem-901"
}
```

In this example, `amount_minor` uses the smallest unit permitted by the system's currency convention; for VND in this example, that is one dong. Do not use floating-point numbers to represent monetary amounts.

Identity, policy, state, and decision fields are generated or verified by the server. Clients do not send this entire event for the server to store as verified truth.

`event_id` identifies the event; `correlation_id` links related steps; `idempotency_record_id` links the result to the command intent. They serve different roles. Knowing one of these IDs does not imply permission to read the associated data.

In asynchronous systems, occurrence time and ingestion time can differ. Timestamps assist investigations but do not guarantee absolute causal ordering across machines. Object versions and links to prior events help explain ordering within the scope of a single object.

## 6. Recording reasons in business processing flows

A suitable flow for the refund example is:

```mermaid
sequenceDiagram
    participant U as Command sender
    participant S as Refund service
    participant D as Database
    participant W as Submission worker
    participant P as Payment gateway
    U->>S: Send approved request + version + idempotency key
    S->>S: Authenticate and normalize command
    S->>D: Begin transaction, lock required records
    S->>S: Verify permissions, state, reason, approval, limit
    S->>D: Save changes + audit + outbox + idempotency result
    D-->>S: Commit succeeded
    S-->>U: Accepted, pending processing
    W->>D: Read committed outbox
    W->>P: Submit refund using stable identifier
    P-->>W: Result or status requiring reconciliation
    W->>D: Save state transition and corresponding audit
```

The diagram illustrates the accepted branch. Rejection and rollback branches must be handled per section 8.

### 6.1. Verify first, write together with the change

For sensitive operations where auditing is mandatory, the business change and the minimal audit record should reside in the same database transaction, or use an explicitly designed mechanism with equivalent guarantees.

If a mandatory audit record cannot be saved, the transaction must roll back. Do not return success and then attempt to record the reason in a step that can be skipped. At the same time, avoid forcing the transaction to wait on a remote log analytics service: store the minimal record or outbox locally and forward after commit.

If audit and business data live in two independent databases, issuing two consecutive writes does not automatically create atomicity. With an outbox, what is guaranteed at commit time is that both the state change and the intent to emit the event were durably saved together. Delivery to the target audit store still requires retries, backlog detection, and deduplication by `event_id`.

### 6.2. Maintain business invariants under concurrent requests

Two requests that both carry valid reasons can still sum up to exceed the refundable amount. Recording a reason does not prevent this race condition.

The system must protect limit checks and updates with an appropriate mechanism, such as locking on an aggregate record, conditional updates with affected-row verification, or version control with conflict handling. Every flow modifying the same limit must follow the same convention.

Audit records should take before/after balances directly from that protected update. Do not recompute them via an ad-hoc query after commit and attribute the result to the transaction that just occurred.

### 6.3. Illustration using Java-style pseudocode

The snippet below illustrates boundaries and processing responsibilities, not complete standalone runnable code. Repositories and helpers represent components of a hypothetical application.

```java
Receipt submitRefund(SubmitRefund command, AuthenticatedPrincipal principal) {
    // Fingerprint is computed by the server from the normalized command content.
    String fingerprint = fingerprints.forSubmitRefund(command);

    return tx.required(() -> {
        IdempotencyEntry entry = idempotency.lockOrCreate(
            principal.tenantId(),
            principal.subjectId(),
            "REFUND_SUBMIT",
            command.idempotencyKey(),
            fingerprint
        );
        entry.requireSameFingerprint(fingerprint);

        RefundRequest request = refundRequests.lockById(
            principal.tenantId(), command.refundRequestId()
        );
        authorization.requireCanSubmit(principal, request);

        if (entry.isCompleted()) {
            // Object-level permission is still checked before returning the cached result.
            return entry.savedReceipt();
        }

        request.requireVersion(command.expectedVersion());
        request.requireState(RefundState.APPROVED);

        RefundPolicy policy = policies.currentFor(request);
        reasons.validateForSubmission(request.recordedReason(), policy);
        approvals.requireCurrentlyValidFor(request, policy);

        Order order = orders.lockById(request.tenantId(), request.orderId());
        order.requireRefundableState();

        RefundSnapshot before = RefundSnapshot.capture(request, order);
        order.reserveRefund(request.amount());
        request.markSubmissionPending();

        orders.save(order);
        refundRequests.save(request);

        // Take the reason from the approved request, not a new reason from the submit command.
        audit.append(AuditEvent.refundReserved(
            principal, request, policy, before, order
        ));
        outbox.enqueueRefundSubmission(request);

        Receipt receipt = Receipt.accepted(request.id(), request.version());
        idempotency.complete(entry, receipt);
        return receipt;
    });
}
```

For this pseudocode to hold security value, the implementation must satisfy these conditions:

- `principal` comes from a trusted authentication mechanism; querying by tenant does not replace per-object permission checks.
- `lockOrCreate` relies on a unique constraint for the key scope and handles contention when two transactions insert simultaneously. It must not write the completion result in a transaction independent of the business logic.
- `authorization` checks both action permission and object scope. Rules for re-reading idempotency results when permissions have been revoked must be clearly defined.
- `approvals` verifies the approver, separation of duties, version, approved content, validity, and revocation conditions under the policy active at execution time. Flows that edit requests or revoke approvals must coordinate locks/versions to avoid checking one state and acting on another.
- `reserveRefund` verifies a positive amount, matching currency, and remaining limit under a shared locking mechanism across related flows. Every flow that reserves, releases, or confirms refunds must jointly protect this invariant.
- Calls saving audit, outbox, business data, and idempotency all participate in the same transaction. Event objects contain captured data rather than holding references that could be mutated unintentionally.
- All lock-acquiring branches must follow a consistent lock order application-wide to limit deadlocks. When a transaction must retry, no extra external side effects are produced.

The submit command contains only the request ID, version, and idempotency key. The reason lives inside the approved request. If a user wants to change the reason, they must go through the appropriate edit-and-reapprove flow.

Do not call the payment gateway inside the transaction and assume a database rollback will reverse an external refund. Such side effects require a dedicated protocol, stable identifiers, and reconciliation.

## 7. Idempotency: one intent, one business change

When a client loses connectivity after commit, the user may resend the command. The system must distinguish:

| Scenario | Desired handling | Meaning for audit |
| --- | --- | --- |
| Same key, same content, completed result | Return stored result per current permissions | Do not create an additional business refund event |
| Same key, different material content | Reject as conflict | May record a conflict attempt; do not record as a new successful transaction |
| Same key, initial request still processing | Wait with timeout or return in-progress status per API contract | Do not initiate a second side effect |
| Different key, same refund request already submitted | State machine and business constraints prevent resubmission | Do not rely solely on keys to prevent duplicate refunds |
| Submitted externally, outcome unknown | Keep awaiting verification and reconciliation | Do not record definite failure and refund again |

Key scope typically needs binding to tenant, subject or client, and action, depending on the product contract. Do not treat a key as a secret granting access to read someone else's result.

The fingerprint must reflect command semantics. For creating or editing a request, amount, currency, reason, and related evidence can be material data. For submitting an approved request in the example, the ID and version bind to the stored content; the workflow must ensure the version changes whenever material content changes.

A technical `REQUEST_REPLAYED` trace can be saved for investigation, but it must be distinguished from a new reservation or refund. Key retention duration and post-expiry handling must match the business lifecycle; deleting a key must never make an already refunded item refundable again.

The outbox can redeliver events. Recipients must deduplicate using stable identifiers. For payment gateways, use the gateway's idempotency capability per its contract if supported; when unsupported or when outcomes are uncertain, reconciliation mechanisms are required. Do not claim exactly-once processing across all systems solely because an internal idempotency table exists.

## 8. Recording rejections, rollbacks, and automated actions

### 8.1. Store both the requested reason and the rejection reason

When a command is blocked, both pieces of information are useful:

```text
requested_reason_code = DAMAGED_ITEM
outcome               = REJECTED
decision_code         = APPROVAL_SCOPE_MISMATCH
```

This example shows the user requested a refund for a damaged item, but the system rejected it because the approval did not cover the request content. If only `reason=invalid` were stored, investigators would lose both the context and the basis for rejection.

There is no need to return all permission check details or audit contents to the client. External messages and internal investigative data may differ, as long as they do not create a misleading description of the outcome.

### 8.2. Rolled-back records are not durable audits

If a rejection event is saved inside a transaction and an exception rolls it back, that event is also lost. Blocked attempts may need to be recorded via a separate post-rollback path or an independent security event collection mechanism.

This path must bound data, control load, and clearly mark `REJECTED` or `ERROR`; it must not masquerade as a committed business change. Nor should it record "successfully rejected" before knowing the system actually prevented side effects.

Every mechanism has its own limits: a process crash between rollback and event emission can lose the trace if the design only attempts to write afterward. For higher assurance requirements, a dedicated durable intake/recording model is needed alongside monitoring and reconciliation. An independent audit transaction does not by itself prove the business transaction committed.

If the commit outcome is unknown due to a connection error, verify using the command identifier or idempotency record. Do not immediately assign `REJECTED` to an unknown-outcome scenario.

### 8.3. Automated actions also require a basis

An automated job canceling an order without a human typing a reason still has a business reason, such as `PAYMENT_TIMEOUT`. Record the service identity, rule code and version, evaluation timestamp, and key values used.

If a service executes on a human's request, preserve both the initiator and the executing service. Do not replace every identity with `SYSTEM`, as that breaks accountability and the causal chain.

## 9. Protecting reason data itself

Reason data can contain user-controlled content and sensitive information. A weak audit feature can become a channel for leaks or hiding behavior.

### 9.1. Prevent log injection and content execution on display

- Use structured formats and proper encoders; do not manually concatenate input strings into a log line.
- Handle control characters and enforce size limits at the intake boundary. Do not let user-entered newlines forge a fake event.
- Use parameterized queries when storing or searching; a reason is data, not an SQL fragment.
- When displaying on an audit page, escape content according to the output context. Never render user-entered HTML as trusted content.
- If exporting to spreadsheets, mitigate formula interpretation risks per the export format. A string safe in JSON is not automatically safe in every consumer.

Sanitizing content for safety must not silently alter the meaning of a declaration. If preserving the raw input is required for investigation, it needs a defined purpose, authorization, and retention policy; do not retain all raw data by default.

### 9.2. Do not turn reason boxes into a secret store

Do not record passwords, access tokens, API keys, or full payment details in reasons. Limit unnecessary personal and health data. Rather than pasting entire customer conversations, reference a protected case record if that meets audit needs.

Scanning and masking sensitive data help reduce risk, but do not replace proper form design and input guidance. Exports, search indexes, analytical replicas, and backups also fall under audit data governance.

### 9.3. Authorize reading and modifying audits

Someone authorized to process refunds is not automatically authorized to view every reason across every tenant. Audit read permissions must follow role, tenant, object, and intended purpose. Search, evidence file downloads, and bulk exports must all be controlled.

Application accounts should have least privilege, preferring append-only audit writes per the designed protocol. Modifying or deleting history requires a separate controlled mechanism. For corrective actions, adding a new event linked to the old record preserves the explanatory trail.

Against very high database privileges, merely naming a table `append_only` or computing hashes is not enough to prevent tampering. Higher protection may require separating administrative roles, shipping copies to an independent system, or immutability retention locks for a defined period. Choices must match the system's threat model.

Retention and deletion periods must be determined by operational needs and product requirements. Never set a single universal duration for all data and all organizations.

## 10. Using reasons to detect abuse

Structured reason codes enable querying across many decisions rather than reading individual descriptions one by one:

- Does one account use `OTHER` for most refunds while peers in the same role rarely use it?
- Are there many refunds just below the approval threshold for the same customer, order, or initiator within a time window?
- Do the approver and requester share an identity or have an unusual relationship under the organization's separation-of-duties rules?
- Is one piece of evidence reused across multiple unrelated targets?
- Are there multiple rejections due to scope mismatch followed immediately by success through an exception path?
- Do refunds spike with copy-pasted explanations and missing corresponding case files?

These are signals for investigation, not automatic proof of fraud. Cross-check workload, assignments, and business context. Never turn raw statistics into an automated accusation.

Analytics also do not replace direct controls. For instance, a report detecting duplicate refunds does not compensate for missing transactions or limit checks at processing time.

## 11. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing only free-form `reason_detail` | Hard to aggregate, prone to vague descriptions | Combine versioned reason codes with purposeful descriptions |
| Trusting `approved_by` from request body | Users can fabricate approver identities | Look up and verify approvals on the server |
| Letting `reason=EMERGENCY` skip permission checks | Reason becomes a privilege bypass path | Model exceptions as actions with dedicated permissions and conditions |
| Saving reason after returning success | Changes occur without an investigative basis | Write mandatory audit data in the same transaction |
| Storing reason only on a mutable record | History changes whenever current data changes | Use versioning or bounded snapshots |
| Checking only that approval ID exists | Misused or reused approvals | Bind to target, content, version, and validity |
| Requiring reasons only in the UI | APIs, jobs, or internal tools can bypass | Enforce in the shared business service across entry points |
| Emitting a new success event on every retry | Reports overcount transactions | Distinguish technical retries from business changes |
| Using `correlation_id` as proof of permission | Confuses observability linkage with access rights | Verify identity, permissions, and scope independently |
| Logging full requests into audit | Leaks secrets, personal data, and uncontrolled input | Select fields by schema and investigative purpose |

## 12. Testing logic attack scenarios

Tests must verify both **business outcomes** and **the trail explaining those outcomes**. Checking only HTTP status or finding a single log line is insufficient.

| Scenario | Expected business outcome | What to verify in audit |
| --- | --- | --- |
| Call API directly omitting required reason field | Operation not performed | If policy records attempts, appropriate denial code and no success event |
| Send valid reason for cross-tenant target | No change and no target data leaked | Trail uses minimal data; reason does not grant access |
| Send reason code not belonging to the action | Rejected per contract | Distinguish client-requested code from server decision code |
| Send approval ID from another order | Rejected | Record scope check outcome, not recorded as approved |
| Edit amount, reason, or evidence after approval | Not executed using old approval | Reflects new version or reason it is no longer valid |
| Requester attempts self-approval | Rejected if violating separation of duties | Can link requester and approver identities |
| Two concurrent requests exceed total limit | Total refunded and reserved stays within limit | Only committed changes have matching events; before/after balances consistent |
| Response lost after commit, retry with same key | Returns old result, no additional reservation | Only one business event for that change |
| Reuse key with different payload | Rejected as conflict | No success event created for the new content |
| Submit same request with a new key | State machine prevents duplicate execution | No second reservation for the same state transition |
| Mandatory local audit store fails to write | Sensitive transaction rolls back per design | No success record describing an uncommitted change |
| Remote audit analytics store temporarily disconnected | Committed outbox retained for forwarding | No lost events; replay does not duplicate target records |
| Reason contains newlines, HTML, or oversized data | Bounded and handled per contract | No forged lines, no content execution, viewer does not break |
| Reason contains test token | Blocked or handled per data policy | No secrets appear in audit or exports |
| Unclear whether payment gateway received command | Not automatically refunded as a new request | Status reflects unknown and includes reconciliation link |

For concurrency tests, actively coordinate transactions so they read together or contend on the critical point; sending two requests sequentially does not test the same race condition. For audit/outbox failure tests, inject failures at the exact storage or forwarding point and verify actual database state.

Test data must use synthetic identities, tenants, and evidence. Do not put real secrets into tests merely to test masking features.

## 13. Shipping to production while keeping reasons high-quality

Forms should ask contextually: "Why is this refund needed?" and request the matching type of evidence. Overly long lists or forcing a paragraph for every minor action easily leads to copy-pasting and perfunctory entries.

Requirements can be tiered by action sensitivity. For example, a minor change uses a reason code and automated context; a price override or large refund requires a description, evidence, and separate approval. Regardless of UI differences, the exact same invariant must be checked on the server across APIs, admin portals, batch jobs, and internal support tools.

States should be presented accurately: "request saved," "awaiting approval," "accepted for processing," "refund confirmed." Never use a single "success" label for every stage if it misleads users or investigators.

Once a reason is tied to an effective decision, editing the explanation must go through a traceable correction action. If an edit alters the basis of an approval, the approval must be re-evaluated per policy rather than simply editing a text field in an admin panel.

## 14. Principles to uphold

Business reason recording is valuable when it links **the claim, verified basis, accountable subject, versioned object, and actual outcome**. A mandatory text box is only the starting point.

In business logic security, uphold these principles:

1. Reasons explain requests; object-level permissions and business invariants decide whether requests execute.
2. Approval covers defined content. Modifying material content must not continue relying on an old approval.
3. Auditing of committed changes must be transaction-consistent. Rejections, rollbacks, and unknown outcomes need distinct semantics.
4. Idempotency and state machines guard against duplicate execution; the trail must distinguish a retry from a new business change.
5. Reason data must be protected for integrity, access control, and collection minimization like other sensitive business data.
6. Tests must prove both abuse prevention and the ability to accurately explain what occurred.
