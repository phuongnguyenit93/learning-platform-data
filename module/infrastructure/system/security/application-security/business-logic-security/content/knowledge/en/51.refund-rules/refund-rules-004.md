# Refund approval

Refund approval is the decision permitting the execution of a specific refund obligation, within a defined scope and under defined conditions. It is not an `approved=true` flag sent by the client, nor does it prove that money has been returned to the customer.

In the **Refund Rules** chapter, this topic protects the intersection between human authority and the system's financial impact. A workflow might validate amounts accurately yet still be abused if the requester self-approves, changes the recipient after approval, or reuses the same approval for multiple refunds. This lesson focuses on business invariants, state machines, object-level permissions, transactions, idempotency, and testing logic attack scenarios.

After this lesson, you will be able to:

- Distinguish between being eligible for refund, being approved, and having executed a refund.
- Design approvals bound to an immutable snapshot of business content.
- Apply separation of requester and approver, thresholds, and permission scopes.
- Arbitrate concurrent requests so approvals or refunds never exceed budget.
- Handle content edits, revocations, expirations, and unclear payment outcomes while preserving auditability.

## 1. Three questions that must be answered separately

| Question | Decision type | Example |
| --- | --- | --- |
| Can this item be refunded? | Eligibility | Returned goods received per workflow, capture is real, and refundable portion remains |
| Who is permitted to approve this item? | Approval | Approver within right scope, sufficient limit, and not the requester |
| Has the money been refunded yet? | Execution | Refund operation has a confirmed success outcome from the payment source |

The three answers can differ at the same point in time:

```text
eligibility = ELIGIBLE
approval = APPROVED
execution = PENDING
```

This state means the refund has been permitted, yet has no final monetary outcome. The UI must not display "refunded" merely because the approval workflow finished.

Conversely, a transaction having remaining refundable balance does not mean every user is authorized to decide to refund it. Financial budget is a necessary boundary, not a substitute for authority and business basis.

## 2. Identifying the object to be approved

### 2.1. Request, snapshot, approval, and operation

A design may separate these objects:

| Object | Role |
| --- | --- |
| Refund case | Business case, such as cancellation, return, or over-collection |
| Refund request | Proposal to refund a specific scope of the case |
| Request revision/snapshot | Content version reviewed by the approver |
| Approval decision | Decision vote of a principal on the exact revision |
| Approval permit | Execution right granted after approval conditions are satisfied |
| Refund obligation/operation | Obligation and operation executing the permitted refund |
| Execution attempt | Technical attempt calling the payment system |

One case can have multiple valid partial requests. One request can have multiple revisions after content edits. Multiple network retries must not create multiple refund obligations for the same approved item.

### 2.2. What must a snapshot contain?

Critical content should include:

```text
tenant_id
refund_case_id
request_id + revision
order_id + order_line_allocations
source_capture_ids + source_amount_allocations
refund_amount + currency
refund_destination_policy + verified_destination_reference
reason_code
eligibility_evidence_references + relevant_versions
requester_business_identity
policy_version + required_approval_route
```

Document references must bind to versions or appropriately protected evidence. If a document can still be completely replaced after approval while keeping the same ID, a snapshot storing only that ID is insufficient to know what content the approver saw.

Sensitive payment data need not be copied into the snapshot. Use verified references and permitted display info, yet sufficient to distinguish source of funds, refund destination, and decision scope.

The server generates the canonical snapshot and fingerprint. The approver submits request ID, revision, and decision; the server verifies against the current record. A client-computed hash does not guarantee the approved content is valid.

### 2.3. Which field changes require re-approval?

Under this lesson's model, material changes create a new revision and make prior votes no longer count toward the new revision, including:

- Amount, currency, or allocation across source captures.
- Order, line items, quantities, or refundable basis.
- Payout destination or refund method.
- Reason affecting policy.
- Evidence or eligibility conditions relevant to the decision.
- Content altering the approval route or control conditions.

Even reducing the amount must follow published versioning rules, rather than automatically reusing votes on a different snapshot. Supplemental notes that do not affect the decision may be stored append-only if policy permits.

Approval is not a signature for "any future content" of the request.

## 3. Business security invariants

### 3.1. Approval is valid only on the exact content

A decision may be bound by:

```text
ApprovalBinding = (
    tenant_id,
    request_id,
    revision,
    snapshot_fingerprint,
    policy_version
)
```

When content no longer matches, the approval must not be used to create an operation under the new content. Execution endpoints must also not accept an arbitrary `amount` or `destination` and rely on a valid approval ID to skip verification.

### 3.2. Requesters do not self-satisfy approval conditions

Under the requester–approver separation rule:

```text
requester_business_identity != counted_approver_business_identity
```

If two approvers are required, there must be two distinct business identities with the right roles and scopes. Two login sessions or two accounts linked to the same person do not automatically constitute two independent people.

An executing service account must not become a way to obscure the initiator. Audits must retain both the original requester and the service acting on their behalf. A service ID differing from the requester ID does not mean separation of duties has been satisfied.

This mechanism does not by itself prevent collusion between different individuals. It creates constraints, evidence, and control points to reduce the risk of one person unilaterally deciding the entire flow.

### 3.3. Refunded and reserved amounts do not exceed limits

For a capture, in the basic model without disputes or special adjustments:

```text
C = succeeded captured amount
R = succeeded refunded amount
H = amount reserved for unresolved refund obligations

When granting additional refund right x:
    x > 0
    R + H + x <= C
```

Refund limits by case or line item may be smaller than the capture's remaining balance. For example, if only one item return is accepted, the rest of the order's balance cannot be used to refund other items.

Both layers must be protected:

```text
Remaining refundable source funds
AND
Remaining refund entitlement of the business basis
```

If there are disputes, reversals, multiple methods, or source restrictions, the model must add the relevant conditions. The basic formula does not replace business and integration policies.

### 3.4. One approval does not create multiple refund obligations

A permit is granted for exactly one business obligation with the approved content. Technical retries do not consume extra funds and do not spawn new obligations.

Constraints such as these may be used:

```text
UNIQUE (tenant_id, request_id, revision, effective_approver_identity)
UNIQUE (tenant_id, approval_permit_id) on created refund obligations
UNIQUE (tenant_id, refund_obligation_id, financial_effect_type)
```

These are constraint ideas, not complete DDL. If withdrawing votes or replacing decisions is allowed, record a linked subsequent action and clearly determine which vote remains effective, rather than overwriting history.

Do not enforce uniqueness across the entire order because multiple partial refunds may be needed. Uniqueness must track the exact request, basis, and effect.

### 3.5. A wrong refund cannot be legitimized by approval

Approval does not make a non-existent capture real, does not turn an uncaptured authorization into refundable balance, and does not permit exceeding amounts or object-level permissions.

Foundational conditions must be checked server-side at request submission, at approval finalization, and at appropriate execution points. Authorized approvers must still operate within the system's invariants.

## 4. Designing scoped approval policies

### 4.1. A generic role is insufficient

The `refund:approve` permission should be evaluated alongside attributes:

```text
approver
tenant / business unit / merchant account
order and source capture
amount + currency
reason type and risk level
requester
refund destination
case status and evidence
```

A staff member authorized to approve for unit A cannot approve unit B merely by guessing a request ID. Someone with a high limit in one currency does not automatically hold the same numerical limit in every currency.

### 4.2. An illustrative approval route

The levels below only illustrate how internal policy can be expressed:

| Case | Illustrative approval condition |
| --- | --- |
| Routine refund, small value | One independent approver within right scope |
| Value exceeding group threshold | Tier with matching limit or additional approval tier |
| Changed destination, exception reason | Dedicated control route and supplemental evidence |
| Signs of splitting or risky case | Evaluated against cumulative related scope, may require multiple people |

Do not treat the illustrative table as a universal default rule for every business. Actual policy must specify exact thresholds, calculation methods, roles, and check timings.

If thresholds must be compared across currencies, establish conversion rules, exchange-rate sources, and an appropriate fixed timestamp for the decision. Do not directly sum figures in different currencies or let the client choose an exchange rate to alter the approval route.

### 4.3. Preventing splitting to evade thresholds

A threshold applied only per request can be bypassed via multiple small requests. Define aggregation groups, such as by case, capture, order, or principal and time window per policy.

The group must accurately count relevant items, including approved or reserved items if policy requires. Do not look only at finalized refunds while other proposals are pending.

Total checks and approval-route locking must be arbitrated when multiple requests run concurrently. If two requests read the same stale total, both might slip into the lower route even though the subsequent total exceeds the threshold.

Traces of withdrawn or rejected proposals may still be needed for abuse evaluation. Do not let withdrawing a request erase history used to detect splitting.

## 5. State machine of approval and execution rights

### 5.1. Request lifecycle

An illustrative model:

```text
DRAFT -> SUBMITTED -> IN_REVIEW -> APPROVED
                         |
                         +-----> REJECTED
                         |
                         +-----> NEEDS_CHANGES -> new revision

SUBMITTED / IN_REVIEW -> WITHDRAWN or EXPIRED
```

State transition rules must be enforced server-side:

| Transition | Primary condition |
| --- | --- |
| `DRAFT -> SUBMITTED` | Complete content, valid object permissions, eligible to enter review |
| `SUBMITTED -> IN_REVIEW` | Snapshot fixed and approval route determined |
| `IN_REVIEW -> APPROVED` | Sufficient valid votes, sufficient remaining budget, and eligible to grant execution right |
| `IN_REVIEW -> NEEDS_CHANGES` | Edit requested; new content must follow a new revision |
| `IN_REVIEW -> REJECTED` | Authorized rejection decision with reason |
| `WITHDRAWN / EXPIRED` | Proposal closed per policy; history not deleted |

One recorded approval vote does not necessarily make the request approved immediately. Another approval tier or final condition may still be missing. Responses should distinguish "your vote was recorded" from "approval completed."

### 5.2. Permits have their own lifecycle

After finalizing approval, the system can issue a permit:

```text
ACTIVE -> CONSUMED
   |
   +----> REVOKED
   |
   +----> EXPIRED
```

- `ACTIVE`: still usable to create the exact approved refund obligation.
- `CONSUMED`: bound to an execution obligation/operation, cannot create another item.
- `REVOKED`: unused right revoked by a valid decision.
- `EXPIRED`: unused right has passed its deadline.

In this lesson's model, `expires_at` is the deadline to consume the permit and create the authorized operation. It does not automatically turn an already-created or externally sent operation into a failure.

If policy requires an actual dispatch deadline to the provider, model an additional deadline and corresponding check gate. Do not infer that an operation-creation deadline also guarantees when the network request is sent.

### 5.3. Execution status must not be mixed with approval decisions

An operation may follow this flow:

```text
CREATED -> PROCESSING -> PENDING -> SUCCEEDED
                 |
                 +-> UNKNOWN -> PENDING / SUCCEEDED / FAILED_FINAL
```

Approval may still be recorded as granted, while the permit is consumed and the operation is unknown. Those are three separate facts.

Under a conservative model, a final-failed operation does not automatically make a consumed permit active again. If re-issuance or changing execution plan is needed, it requires a policy-permitted decision, budget re-check, and proof no unclear effect remains from the prior attempt.

Technical retries for the same unknown-outcome task use the same business identifier and appropriate deduplication. It is not a new refund request exempt from approval.

## 6. Finalizing approval inside a transaction

### 6.1. Choosing when to reserve budget

This lesson adopts the model of **reserving budget when final approval is finalized**, simultaneously issuing an active permit:

```text
Draft / under review:
    does not occupy refund budget yet in the illustrative model

Finalizing approval:
    re-check + claim source funds + claim case entitlement
    + issue permit + save audit in the same transaction
```

This approach prevents drafts from holding money indefinitely. In return, a request reviewed by an approver might still fail finalization if the budget changed. The UI must report the exact reason, never silently reducing the amount to push the request through the final step.

A system may choose to reserve earlier if the business requires, provided it defines deadlines, limits, and release rules. Any held budget must appear in concurrency checks.

### 6.2. Vote recording and permit issuance flow

The snippet below is **pseudocode**, focusing on decision boundaries:

```text
approveRefund(context, command, idempotencyKey):
    reviewer = authenticateAndResolveBusinessIdentity(context)
    authorizeReadAndReview(reviewer, command.requestId)
    fingerprint = approvalCommandFingerprint(command, reviewer)

    response = transaction:
        action = claimIdempotency(
            reviewer.scope,
            idempotencyKey,
            fingerprint
        )

        if action.alreadyExists:
            require action.fingerprint == fingerprint
            require reviewer may read action.result
            return action.savedResult

        lock relevant policy group, request, case budgets
             and capture budgets in a stable shared order

        request = loadCurrentRequest()
        require request.revision == command.expectedRevision
        require request.snapshotFingerprint == command.expectedFingerprint
        require request.state == IN_REVIEW

        require reviewer is authorized for this scope and amount
        require reviewer.businessIdentity != request.requesterBusinessIdentity
        require relevant evidence is still eligible
        require no incompatible final decision exists

        appendImmutableApprovalDecision(
            requestRevision = request.revision,
            reviewer = reviewer,
            decision = APPROVE
        )

        route = evaluateCurrentApprovalRoute(request, relatedRequests)
        votes = loadEffectiveDecisionsForThisRevision()

        if not route.isSatisfiedBy(votes):
            response = reviewStillPending(request, route)
        else:
            require current finalization conditions hold
            require enough refundable money on each source capture
            require enough unclaimed entitlement on the refund case

            claimSourceAndCaseBudgets(request.allocations)
            permit = createActivePermit(
                binding = request.snapshotBinding,
                amount = request.amount,
                allocations = request.allocations,
                expiresAt = policyDefinedDeadline
            )

            request.state = APPROVED
            appendFinalApprovalAudit(request, permit, votes, route)
            appendOutbox(REFUND_APPROVAL_READY, permit.id)
            response = approvalCompleted(request, permit)

        saveIdempotentResult(action, response)

    return response after successful commit
```

Conditions and figures used for finalization must lie within the same concurrency boundary. Two transactions that both saw "enough money" before locking must not both claim past the limit.

If the request is already finalized, a duplicate action must replay or return the appropriate current state, without issuing a permit again. Unique constraints support this decision but do not replace quantity and authority logic.

### 6.3. Finalizing approval route against true state

Suppose a request required only one approver when submitted. Before finalization, another request in the same group pushes the cumulative total into a two-approver route.

The finalization step must re-evaluate the route against current policy and authoritative totals. The recorded vote may still be valid, yet insufficient to issue a permit. Do not keep the "only one person needed" conclusion from an old screen and ignore the new total.

With multiple tiers, verify the exact role of each vote, not just `count(approvals) >= 2`. Two lower-tier people do not replace one higher-authority tier if policy requires that tier.

### 6.4. Evidence and permissions can change while waiting

Evaluate permissions at vote recording and at gates prescribed by policy. If policy requires permissions or approvals to remain valid at finalization, revoked or ineligible votes must no longer be counted.

Snapshots store policy versions to explain decisions, yet should not become a way to bypass immediate blocks or revocations. Clearly specify which changes force re-evaluation and which apply only to new proposals.

Do not implicitly extend an expired permission merely because the request was once considered valid.

## 7. Consuming the permit and executing the refund

### 7.1. Consume the exact permit, do not accept new money content

The executor should accept a permit ID or authorized obligation, then read immutable content from the server:

```text
consumeRefundPermit(permitId):
    transaction:
        lock permit, request and linked budget claims
        if permit already consumed:
            return existing refund obligation

        require permit.state == ACTIVE
        require now is before permit.expiresAt
        require permit binding matches approved request revision
        require required execution conditions still hold
        require no effective revocation blocks execution

        obligation = createImmutableRefundObligationFromPermit()
        transfer existing claims to this obligation without releasing them
        permit.state = CONSUMED

        appendAudit(PERMIT_CONSUMED, permit, obligation)
        appendOutbox(EXECUTE_REFUND, obligation.id)

    return obligation
```

"Transfer claim" means changing the reservation holder within the same transaction, not releasing the budget and re-claiming it in another step. If there is a gap, another request could consume the approved money.

The operation must use the exact approved capture, amount, currency, and destination. Do not accept a new `refundAmount` or `destination` from an external message and treat the permit as a blanket license.

### 7.2. Refund destination needs a dedicated policy

Normally, the system should apply a refund destination matching the payment source and method capabilities. Do not transfer money to an arbitrary account just because the caller passed an account number.

If the business supports exceptions, verify the beneficiary, basis, scope, and dedicated approval route. An approval for refunding to the original source must not be used for transferring to another wallet or bank account.

Destination references must be stable enough not to have their content altered after approval. Permissions to edit recipient configuration and approve exceptions must also be evaluated under the separation-of-duties model.

### 7.3. Calling the provider outside the database transaction

Workers send the exact operation with a stable provider idempotency key per integration design. Do not hold budget-locking transactions while waiting on the network.

Outcomes must be classified:

| Outcome | Impact |
| --- | --- |
| Succeeded with evidence matching operation | Convert reserved funds to refunded amount, exactly once |
| Processing | Keep claim, continue tracking |
| Timeout or unclear | Keep unknown state and claim; query/retry with same identifier |
| Verified final failure | Close operation per policy, release matching claim exactly once |
| Mismatched or conflicting result | Keep evidence and reconcile, do not guess outcome |

API responses and webhooks can both report success. Deduplicate by business effect, not solely by each delivery's event ID.

Valid webhook signatures still need verification against provider, merchant account, environment, source capture, amount, and currency. Approval does not make a mis-targeted webhook valid.

### 7.4. Retries must not recreate obligations

If a worker crashes after the provider may have received the request, the next run must recover the same operation. Do not create a new refund request, obtain a new approval, and send more money while the prior attempt's outcome is unclear.

A new technical attempt remains subject to the same obligation's limits. If switching providers or plans after final failure is needed, policy must define how to ensure no duplicate refund remains possible, whether content is still allowed, and whether re-approval is required.

Do not flip `UNKNOWN` to failed merely to release budget and clear the path for another item.

## 8. Revoking, expiring, and cancelling requests

### 8.1. Revocation racing with consumption must have one arbitration point

Both operations must lock or conditionally update the same permit:

```text
If revocation wins:
    ACTIVE -> REVOKED
    do not create new operation
    release claim under safe conditions

If consume wins:
    ACTIVE -> CONSUMED
    execution obligation already exists
    revocation must not assume money cannot move
```

Once an operation has been created, stopping it must follow the execution state machine. If the request was sent externally or outcome is unclear, reconcile; do not merely set permit to revoked and release funds.

Similarly, an expiration job may only release claims of unconsumed permits when atomically arbitrated with the executor. Do not select by timestamp and update multiple tables piecemeal.

### 8.2. Expiration does not erase refunds that already happened

An expired approval does not make a succeeded refund unrefunded. If the provider responds late for an operation authorized on time, handle it according to reality and committed execution conditions.

Approval errors or unexpected outcomes must go through investigation and correction workflows. Do not edit audits, change old operation amounts, or assign a different status to hide that money moved.

### 8.3. Avoiding holding budget indefinitely

Active permits that are not executed can block other valid refunds. Require expiration times, caps on open permits, reconciliation, and assigned owners.

Releasing claims is safe only with evidence that no external effect occurred or final outcome confirmed no refund. Pending/unknown obligations are not idle budget.

## 9. Numerical examples and outcomes to distinguish

### 9.1. Finalizing approval must not ignore pending items

Suppose the same capture:

```text
Captured C = 1,000,000
Succeeded refunds R = 200,000
Held for another obligation H = 100,000

Unclaimed budget = 1,000,000 - 200,000 - 100,000 = 700,000
```

A new request asks to refund 500,000, with eligible grounds and sufficient votes on the right route:

| Step | Refunded R | Reserved H | Unclaimed budget |
| --- | ---: | ---: | ---: |
| Before finalizing new request | 200,000 | 100,000 | 700,000 |
| Finalize approval and issue 500,000 permit | 200,000 | 600,000 | 200,000 |
| Consume permit, provider outcome unclear | 200,000 | 600,000 | 200,000 |
| 500,000 refund succeeds | 700,000 | 100,000 | 200,000 |

If another request asks for 300,000 while the 500,000 permit is active or the operation is unknown, an additional 300,000 must not be finalized on this source of funds because only 200,000 remains unclaimed.

If the 500,000 permit expires before being consumed and no execution operation is verified to exist, releasing brings `H` back to 100,000. However, if the operation is unknown, permit expiration does not permit releasing 500,000.

Suppose the first case only verified a refund entitlement of 500,000. After claiming or refunding that full portion, another request on the same case must not use the capture's remaining 200,000 to refund more without a new basis.

### 9.2. Editing content after approval

Request R-10 revision 3 is approved to refund 500,000 to the verified destination. The requester edits it to 600,000 or changes the destination and then calls the executor with the same permit.

Required outcome:

- The new revision does not match the old permit's binding.
- The executor does not use the new content to send money.
- Executing the new content must go through the appropriate revision and approval flow.
- The old claim is handled per permit/operation state, never arbitrarily added to or released.

Even when the capture still has enough money, lacking approval for the new content remains a blocking reason. Remaining budget does not fix an authority failure.

### 9.3. Two small requests can belong to one large decision

Suppose internal policy requires two approvers when total value in the same group reaches 500,000 or more. The requester splits into two 350,000 requests on the same case.

Evaluated individually, both could pass through a single-approver route. Evaluated by the policy's group, the related total is 700,000 and requires the corresponding route.

Two concurrently running requests must still be arbitrated on the cumulative group. You cannot sum only in the UI or in a post-payout job.

These numbers illustrate a policy, not mandatory universal thresholds. The protective value lies in policies being clearly defined and consistently enforced.

## 10. Bypass paths that must be controlled

### 10.1. Admin portals are not a default exception

If customer APIs perform full checks yet the support portal allows editing `approved` or calling refund directly, the admin path becomes a workflow bypass.

Every path creating a refund effect must pass through appropriate authorization gates: APIs, batches, consumers, support tools, and internal integrations. An operational script with strong credentials must also not silently create refunds detached from basis and accountable actors.

If an emergency workflow exists, it requires dedicated permissions, scope, limits, reason, and audit per policy. It must not exist as a parameter toggled by the requester.

### 10.2. Do not use processing speed to bypass separation of duties

A long-waiting request does not grant the requester permission to approve. Reassignment or delegation mechanisms must be granted with appropriate scope and duration.

If delegation exists, define which business identity is counted to preserve independence. Do not count one person both individually and as a delegate as two approvers for the same decision.

Permissions to alter approval routes, adjust limits, and edit configurations can also directly impact refund capacity; those changes must be appropriately protected and traceable.

### 10.3. If auto-approval exists, model it properly

Some systems allow rules to auto-approve eligible cases. This must be an explicit policy route, with rule version, conditions, limits, and recorded system principal.

Do not fabricate a fake vote under a human approver's name to satisfy quorum. Nor let requests self-select `approvalMode=AUTO` to evade manual routes.

Cases mandating independent human approvers under policy must not be satisfied by calling a differently named service account. Distinguish permitted automated decisions from faking separation of duties.

### 10.4. The approval UI must reflect the exact decision

Approvers must see amount, currency, source capture, item/case portion, refund destination, reason, evidence, and related items affecting thresholds.

The approve button must submit the revision currently viewed. If the request changed, require reloading content to decide on the new version, rather than automatically approving the current version with data the approver never saw.

Hiding buttons only aids UX. Endpoints must still verify permissions, revision, and conditions because callers can send requests outside the UI.

## 11. Approval audit and reconciliation

### 11.1. Chain of basis must link from case to payout

Audits must answer:

| Question | Data to link |
| --- | --- |
| Why was it refunded? | Case, documents, evidence, and relevant versions |
| What content was proposed? | Request, revision, snapshot, and fingerprint |
| Who decided? | Business identity, role/scope, approval mode |
| By which rules was quorum met? | Policy version, route, counted votes, and related total at decision |
| How much authority was granted? | Permit, source-fund allocations, entitlements, and expiration |
| Was the authority used? | Consumption, obligation, operation, and execution tasks |
| What happened to the money? | Provider reference, outcome, timestamps, and applied effects |
| Was it edited, withdrawn, or revoked? | Subsequent actions, actor, reason, and link to prior decision |

Store both the direct operator and the business initiator if a service acts on their behalf. Do not replace the requester with a service ID and lose track of the original principal.

Rejected votes, permission errors, or retries are not succeeded approvals. Audits must classify them so API call counts are not mistaken for effective decisions.

### 11.2. Protecting history and sensitive data

Do not allow regular application accounts to edit/delete recorded decisions to hide mistakes. If withdrawing votes, changing revisions, or correcting errors, record a new action explicitly linked to the old record.

Application-level append-only still requires appropriate storage permissions, backups, and operational procedures; it does not by itself protect against all infrastructure admin privileges. Protection levels must match the system's investigation requirements.

Do not store secrets, sensitive payment info, or unnecessary full personal documents in every record. Audit, export, and evidence-access APIs must enforce tenant and permission scopes.

Reason codes should be standardized, notes length-bounded, and displayed strictly as data. Never let free-text notes substitute for verified grounds.

### 11.3. Reconciling granted authority with moved money

Valuable checks include:

- An active permit exists without sufficient or matching linked claims.
- A refund operation exists without a permit/basis matching the policy route.
- One permit links to multiple obligations outside permitted rules.
- The operation's snapshot does not match approved content.
- The request was edited while votes from an old revision are still counted.
- Refunded or reserved amounts exceed the source capture or case entitlement.
- Permit was revoked/expired yet the executor still created an operation past the effective blocking point.
- Operation succeeded yet claim was not consumed, or operation is unknown while claim was released.
- Split requests, changed destinations, or exception permissions occurring at abnormal frequency.

Reconciliation must examine consistent timestamps and appropriate data sources. A lagging projection may not yet reflect a consumed permit; verify before automatically releasing budget.

When discrepancies are found, preserve evidence and block the exact necessary scope. Do not arbitrarily set requests to approved or operations to failed just to make reports reconcile.

## 12. Testing logic abuse scenarios

Each test case must verify response, revision, effective votes, permit, claim, operation, monetary effect, and post-processing audit.

| Scenario | Required outcome |
| --- | --- |
| Requester self-approves | Vote not counted when policy requires independence |
| Using two accounts with same business identity to pass two-person rule | Not counted as two independent principals |
| Reviewer has right role but wrong tenant/unit/limit | Rejected on exact object and scope |
| Client sends `approved=true` or `force=true` | Does not replace server decision and approval route |
| Edit amount, currency, source, or destination after approval | Binding mismatch; old approval not used for new content |
| Reviewer clicks approve from stale revision screen | Conflict or reload required; does not auto-approve unviewed version |
| Two people finalize last vote concurrently | Only one permit and one final claim set created |
| Same reviewer sends multiple concurrent requests | One effective vote per rule, no inflated quorum |
| Two requests contend for remaining budget | Total claims do not exceed source funds and entitlements |
| Split requests to evade threshold | Route calculated by policy-defined group and timing |
| Same key, same content, retry after lost response | Decision replayed; no extra votes/permits/claims created |
| Same key but changed request, revision, or decision | Content conflict, new intent not applied |
| Consume same permit multiple times or across workers | Same obligation, does not create multiple refunds |
| Revocation/expiration concurrent with consume | Single arbitrated outcome; never both releases claim and allows execution |
| Operation unknown then expiration job runs | Does not release claim based solely on permit deadline |
| Reviewer has permissions revoked while waiting | Validity checks applied per policy at relevant gates |
| Outbox write fails during finalization or consume | Related local changes roll back, no skewed state left behind |
| API response and webhook both report refund succeeded | Single monetary effect, claim consumed exactly once |
| Validly signed event with wrong merchant/capture/currency | Not applied to current refund; evidence retained for reconciliation |
| Support staff calls direct refund path without basis | Does not bypass permission and approval gates |
| Switch to different payout destination via execution message | Content outside authorized snapshot rejected |

Race cases must coordinate operations to hit check and update points simultaneously; sequential runs do not prove concurrency safety.

Also test valid paths: two-tier approval with proper roles, multiple non-overlapping partial requests, withdrawing before execution, expiring unused permits, and retrying the same operation. Overly broad protections should not block other valid refunds on the same order when they have independent valid grounds and budgets.

## 13. Applied exercises

### Exercise 1: Is an old approval sufficient for new content?

Request R-1 revision 2 proposes refunding 400,000 to the original payment source and is approved. Afterward, a support API edits it to 900,000, changes the payout destination, and calls refund with the same approval ID. The capture still has 900,000 remaining.

Identify the conditions that must block this even though sufficient budget remains.

**Solution hint:** Amount and destination no longer match the approved snapshot. The new content requires a new revision and appropriate approval route; the staff member's edit permission must also be checked separately. The executor must not accept new content with the old approval ID and execute it. Sufficient remaining budget satisfies only a financial limit, never generating approval for changes.

### Exercise 2: Concurrency and pending budget

A capture has `C = 900,000`, `R = 300,000`, and `H = 200,000`. Two different requests, each requesting a 250,000 refund with valid grounds, reach the finalization step concurrently.

Calculate unclaimed budget and the arbitration outcome.

**Solution hint:** Unclaimed budget is `900,000 - 300,000 - 200,000 = 400,000`. If the first request claims 250,000, `H` rises to 450,000 and only 150,000 remains unclaimed. The second request cannot be finalized in full for 250,000. Do not ignore the pending 200,000 or silently lower the second request's content while keeping the approval for the old amount.

If the first obligation was already dispatched and is unknown, permit expiration does not return that 250,000 to idle budget. Execution outcome must be known before releasing per workflow.

Refund approval is meaningful when approvers know precisely what they are permitting, the system preserves that decision's scope, and every effect binds to the approved basis. Editing, retrying, revoking, and reconciling operations must preserve that binding chain throughout the refund lifecycle.
