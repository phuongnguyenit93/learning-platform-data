# Staff operator actor — Modeling operational staff in business logic security

## 1. Objectives and scope

In the **Actor Model** chapter, an actor is a subject participating in a business workflow: a customer, staff member, automated service, or integration partner. This lesson uses the term in the sense of a subject and accountability model; it does not discuss the concurrency programming model using actors.

A **staff operator** is an employee using application features to handle work such as customer support, order adjustments, refund intake, request approvals, or error resolution. They often have the ability to alter other people's assets and rights, so they must be modeled more specifically than an account carrying a `STAFF` role.

Within Business Logic Security, this lesson focuses on keeping business rules intact when staff call APIs directly, act on the wrong object, exceed authority, bypass approval steps, or retry requests. The main tools are business invariants, object-level authorization, state machines, transactions, idempotency, and abuse-case testing.

After this lesson, you will be able to:

- Distinguish the executor, the represented person, the affected customer, and the executing service.
- Define staff permissions by action, organization, object, limit, and state.
- Design separation between maker and checker according to appropriate human identity.
- Model acting on behalf of customers, temporary privileges, emergency handling, and background jobs.
- Preserve accountability evidence end-to-end from staff command to external effect.
- Test so that an internal permission does not become a bypass around business rules.

The running example is a hypothetical refund workflow. The limits and roles in this lesson serve design learning only, not a universal policy for every organization.

## 2. Internal staff are still a subject requiring control

Staff may understand the workflow and use internal tools, but that does not prove all their operations are authorized. At least three sources of violation must be considered:

| Source of violation | Example | Controls to consider |
| --- | --- | --- |
| Mistake during legitimate work | Handling store A but selecting an order from store B | Object scope, explicit context, and server-side re-verification |
| Compromised account or session | Another party uses a staff session to issue refunds | Permission limits, sensitive-action confirmation, session controls, and anomaly detection |
| Intentional staff abuse | Self-approving proposals or changing payout destination | Separation of duties, business constraints, and audit evidence |

These groups can produce identical requests. The design does not need to guess intent to block a request with invalid permissions or invalid state.

### 2.1. `STAFF` is not a privilege to bypass business logic

A condition like the following is too broad for many sensitive operations:

```text
If logged in and has ROLE_STAFF:
    allow updating order, status, amount, and recipient.
```

It fails to answer which organization the staff member oversees, which cases they may handle, whether they may change the recipient, and whether the operation fits the current state.

A more meaningful decision is:

```text
Staff member is active
AND has permission for the exact action
AND belongs to the granted organization and unit scope
AND has a valid handling relationship with the object
AND operation is within limits
AND state and content version allow it
AND separation-of-duties and additional confirmation conditions are met.
```

OWASP recommends least privilege, deny-by-default, and per-request authorization checks. For staff operators, these principles must be concretized into object-level and business-scenario permissions. [Source: OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 2.2. Internal channels do not prove authority by themselves

VPNs, internal networks, or admin UIs can help restrict where access comes from. They do not replace checking what the caller may do to a specific order.

Staff APIs, bulk tools, and background jobs still need to go through the corresponding rules. If another endpoint writes state directly, strict checks in the main UI do not yet protect the entire business flow.

## 3. Separating identities properly in an operation

Consider a scenario where support agent `S-17` creates a refund proposal for customer `C-42`, and then service `refund-worker` sends the instruction to the payment provider.

Identities that must be distinguished:

| Component | Meaning in example | Trusted source |
| --- | --- | --- |
| Authenticated account | Staff account `S-17` in use | Verified session or token |
| Accountable human | Normalized personnel record bound to account | Identity source accepted by the organization |
| Represented subject | Customer, if the operation genuinely uses a permitted representation mode | Server-side delegation or support workflow |
| Affected object | Customer `C-42`, order, and related payment | Business data loaded within proper scope |
| Technical executing subject | `refund-worker` | Authenticated service identity |

The affected customer does not automatically become the one who issued the command. The downstream executing service also must not erase traces of the staff member who initiated and the person who approved.

### 3.1. Do not use client data to self-declare identity

Fields such as `staffId`, `approvedBy`, `actingAsCustomer`, or `tenantId` sent by the client are only inputs. They must not replace verified identity and server-side permission relationships.

If a user can choose an organization to work in, the server must verify authority for that organization. Placing the organization in a header makes it no more trustworthy than placing it in JSON.

When a service forwards context to another service, the authenticity and origin of that context must be protected per the architecture in use. Do not trust an identity header called directly from outside without a verification boundary.

### 3.2. Account identity and human identity can differ

One person may have a regular account, an elevated account, or accounts in multiple units. If a rule requires two independent people, comparing two different `accountId` values is insufficient.

For example, a staff member uses account A to create a proposal and then uses their own account B to approve it. By account, maker and checker differ; by control objective, it is still self-approval.

A normalized human identifier appropriate to policy must be used, while also keeping the operating account in the evidence. The account–person link must also be managed and protected; do not guess it merely from display names or user-editable email addresses.

### 3.3. Avoid shared accounts for decisions requiring individual accountability

A shared `support-team` account makes reliably determining who created or approved difficult. If a shared technical identity is needed for the system, separate it from staff initiator identities and human approval decisions.

## 4. Actor profiles need more than a role name

A staff operator description should include:

```text
Identity:
  account, person, employment status, and authenticated session

Scope:
  organization, unit, store, cases, or assigned object groups

Capabilities:
  view, propose, edit draft, submit for approval, approve, cancel, or handle exceptions

Conditions:
  limits, state, content version, authority expiration, and confirmation level

Representation:
  on whose behalf they may act, in which mode, and for what purpose

Accountability:
  no self-approval condition, required evidence, and delegation limits
```

### 4.1. Role is an input to policy

Roles can group commonly used capabilities, but the final decision must consider the relationship to the resource. Refund staff for store A do not implicitly have authority over store B. An approver in unit X does not automatically have authority over every case in the same company.

The decision can be expressed as:

```text
allow = policy(
    staffIdentity,
    requestedAction,
    targetObject,
    currentAuthority,
    businessState,
    verifiedContext
)
```

`currentAuthority` is effective permission data per policy; not a static permission list copied at login and assumed valid forever.

### 4.2. Separate view, proposal, and decision permissions

A staff member may need to view payment status to answer a customer without needing access to all sensitive data or authority to issue refunds. A requester may enter a reason without being allowed to edit the captured amount. An approver may accept or reject without altering contents while keeping the old decision.

Splitting permissions by concrete action reduces blast radius when mistakes or account compromise occur. An `order.update` permission allowing arbitrary writes often hides too many distinct capabilities.

### 4.3. An operation reason is not proof of authorization

A reason field, support ticket ID, or incident ID is useful for traceability. Yet a staff member knowing how to enter a real ID is not enough to prove they are authorized to handle that case.

The server must check that the case belongs to the right organization, relates to the object, and satisfies assignment policy. Avoid using a non-empty `reason` box as the sole condition for unlocking sensitive permissions.

## 5. Policy example: staff operator in a refund workflow

Suppose an order captured 3,000,000 VND, the customer requests a 800,000 VND refund, and the system only refunds to the original payment transaction. The example excludes multiple currencies, chargebacks, or other financial adjustments.

Learning policy:

1. Support staff may create proposals in assigned cases, up to 1,000,000 VND per proposal.
2. An operations group is granted creation authority with a higher limit under a separate decision; typical support roles do not automatically have this permission.
3. Approvers are granted a limit up to 5,000,000 VND for cases within their scope.
4. Every proposal in the example requires an approver who is a different person from the creator.
5. The approval decision binds to the amount, order, original transaction, meaningful reason, and content version.
6. Total confirmed refunds plus amounts reserved for refund do not exceed the captured amount in the model.
7. Staff may not change the refund destination to an arbitrary account.
8. Only the executing service may dispatch instructions externally after the proposal meets all conditions.
9. Retrying the same intent does not create additional refunds.

Per-proposal limits do not automatically prevent splitting one large request into multiple small proposals. If the goal also caps per order, customer, staff member, or time window, those aggregate limits must be defined and guarded separately.

### 5.1. Turning rules into invariants

```text
approvedByPersonId != createdByPersonId

approvedContentVersion = currentContentVersion
  at the time the decision takes effect

confirmedRefundVnd + reservedRefundVnd <= capturedVnd

refundDestination = original transaction linked by the server

Each refund intent has only one recorded business outcome,
even if commands or callbacks appear multiple times.
```

These invariants do not depend on whether staff act via UI, API, batch import, or support tools. Granting more roles also does not automatically disable them.

## 6. Separation of duties and content confirmation

### 6.1. Maker–checker must have business meaning

In the **maker–checker** pattern, one subject creates a proposal and an independent subject reviews and approves it. For the policy in this lesson, independence is evaluated by human person, not just account.

Bypass paths that must be examined:

- Maker switches to their own elevated account to approve.
- Staff acts on behalf of a customer and the system mistakenly records the customer as the maker.
- Maker assigns the approver role to themselves through another administrative permission.
- Bulk approval API lacks self-approval checks even though the single-item API checks it.
- Staff modifies the amount after someone else approved while retaining the old evidence.

Granting permissions and exercising permissions also need separation per the control objective. If someone is permitted to grant themselves approval capability and immediately use that capability on their own proposal, separating role names alone creates no two independent parties.

Two different people can still collude. Maker–checker reduces one layer of risk; it does not prove every decision is honest. Aggregate limits, reconciliation, and anomalous interaction pattern detection can supplement according to risk level.

### 6.2. Approver must confirm the exact transaction

The approval screen should display data sufficient to decide: order, customer, amount, currency, original transaction, reason, and remaining refundable amount. The server must ensure executed data matches the approved version.

`contentVersion` can be used for business-meaningful content and `rowVersion` for technical write conflicts. A change to amount or target transaction increments `contentVersion`; writing internal processing metadata does not necessarily have the same meaning.

When an approval command sends a stale version, require reviewing the contents again. Do not silently substitute the latest version and apply a decision the approver never reviewed.

OWASP Transaction Authorization emphasizes confirming critical data and enforcing server-side controls. In this example, critical data includes amount, target object, and refund destination transaction. [Source: OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 6.3. Additional authentication does not replace authorization

A high-risk operation may require re-authentication or an appropriate assurance level before deciding. That evidence must be verified by the system, valid per policy, and bound to sufficient context of the operation being protected.

Someone who just re-authenticated can still be in the wrong tenant, exceed their limit, or be the creator. Do not use additional authentication results as a flag allowing all business conditions to be skipped.

## 7. Java example: approval decision based on staff context

The following code illustrates part of the policy. Records are built from verified context and server-side data; constructors/mappers are assumed to validate non-null required identifiers and value domains. Do not bind client JSON directly into these types.

`RefundApprovalScope` is the result of loading permissions for the specific staff member and case, not a self-declared permission. Checks such as ensuring additional authentication, session policies, and monetary budgets must be performed further by the orchestration layer.

```java
import java.time.Instant;
import java.util.UUID;

enum StaffMode { DIRECT, IMPERSONATING }

enum RefundState {
    DRAFT, SUBMITTED, APPROVED, EXECUTING,
    UNKNOWN, SUCCEEDED, FAILED, REJECTED, CANCELLED
}

record VerifiedStaff(
        UUID accountId, UUID personId, UUID tenantId, StaffMode mode) {}

record RefundApprovalScope(
        UUID accountId, UUID tenantId, UUID caseId,
        boolean active, boolean mayApprove,
        long limitVnd, Instant validUntil, long policyVersion) {}

record RefundView(
        UUID id, UUID tenantId, UUID caseId, UUID createdByPersonId,
        long amountVnd, long contentVersion, RefundState state) {}

record ApprovalDecision(
        UUID refundId, UUID approvedByAccountId, UUID approvedByPersonId,
        long contentVersion, long amountVnd,
        long policyVersion, Instant decidedAt) {}

final class StaffRefundPolicy {
    static ApprovalDecision approve(
            VerifiedStaff actor,
            RefundApprovalScope scope,
            RefundView refund,
            long expectedContentVersion,
            Instant now) {

        if (actor.mode() != StaffMode.DIRECT) {
            throw new IllegalStateException("DIRECT_STAFF_MODE_REQUIRED");
        }
        if (!actor.tenantId().equals(refund.tenantId())
                || !scope.tenantId().equals(refund.tenantId())
                || !scope.accountId().equals(actor.accountId())
                || !scope.caseId().equals(refund.caseId())) {
            throw new IllegalStateException("FORBIDDEN_SCOPE");
        }
        if (!scope.active() || !scope.mayApprove()
                || !now.isBefore(scope.validUntil())) {
            throw new IllegalStateException("AUTHORITY_NOT_ACTIVE");
        }
        if (actor.personId().equals(refund.createdByPersonId())) {
            throw new IllegalStateException("SELF_APPROVAL_FORBIDDEN");
        }
        if (refund.state() != RefundState.SUBMITTED) {
            throw new IllegalStateException("INVALID_REFUND_STATE");
        }
        if (refund.contentVersion() != expectedContentVersion) {
            throw new IllegalStateException("REFUND_CONTENT_CHANGED");
        }
        if (refund.amountVnd() <= 0
                || refund.amountVnd() > scope.limitVnd()) {
            throw new IllegalStateException("APPROVAL_LIMIT_EXCEEDED");
        }

        return new ApprovalDecision(
                refund.id(), actor.accountId(), actor.personId(),
                refund.contentVersion(), refund.amountVnd(),
                scope.policyVersion(), now);
    }
}
```

Points to observe:

1. Customer impersonation mode cannot be used to approve refunds under the policy in question.
2. Checks both which account owns the permission and which case the permission applies to.
3. Compares creator and approver using the normalized `personId`.
4. Authority expiration is evaluated from a trusted time source, not from a client-declared timestamp.
5. Result captures account, person, amount, and content version.

`ApprovalDecision` is internal data describing a decision, not a token the client can send back to self-prove approval. If passed across a service boundary, an origin authentication mechanism and current applicability check per design are required.

This function does not yet persist data and does not prevent two processes from simultaneously making decisions on a stale copy. Saving the decision, reserving refund budget, and transitioning state must be coordinated consistently.

## 8. Binding permissions to state machines and transactions

### 8.1. Refund workflow in the example

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit valid contents
    SUBMITTED --> DRAFT: Return for edits per granted authority
    SUBMITTED --> REJECTED: Reject
    SUBMITTED --> APPROVED: Independent approval and budget reservation
    APPROVED --> CANCELLED: Cancel before execution and release budget
    APPROVED --> EXECUTING: Service atomically claims execution
    EXECUTING --> SUCCEEDED: Verified successful result
    EXECUTING --> UNKNOWN: Outcome not yet determined
    EXECUTING --> FAILED: Verified final failure
    UNKNOWN --> SUCCEEDED: Reconciliation succeeds
    UNKNOWN --> FAILED: Verified cannot succeed late
```

In this model, the monetary budget is reserved upon transitioning to `APPROVED`. Pending proposals do not yet consume that budget; therefore, having approval permission does not guarantee approval will succeed if another proposal already exhausted the remaining amount.

On refund success, move the reserved amount to the refunded amount. On verified final failure or safe pre-execution cancellation, release the reserved portion. The `UNKNOWN` state holds its budget until an appropriate conclusion is reached.

### 8.2. Checking the right person is not enough to prevent over-refunding

Suppose the remaining refundable amount is 1,000,000 VND. Two independent staff members simultaneously approve two proposals of 800,000 VND each. Both may have the right role, right case, and no self-approval, yet the 1,600,000 VND total still exceeds refundable capacity.

A transaction flow can be structured as follows:

```text
BEGIN TRANSACTION
  1. Load and lock the budget record of the original payment.
  2. Load the proposal in the right tenant and lock in a consistent order.
  3. Load/check permissions, case, and confirmation conditions per policy.
  4. Evaluate StaffRefundPolicy against the current version.
  5. Reserve budget via conditional update.
  6. Transition SUBMITTED -> APPROVED, store approver evidence.
  7. Store required events or outbox.
COMMIT
```

Every path modifying the same budget or the same proposal must respect that locking/versioning protocol. Transactions do not automatically protect other statements writing directly outside the protocol.

### 8.3. Conditional budget update example

```sql
UPDATE payment_refund_budget
SET reserved_refund_vnd = reserved_refund_vnd + :refund_vnd,
    row_version = row_version + 1
WHERE tenant_id = :trusted_tenant_id
  AND payment_id = :verified_original_payment_id
  AND :refund_vnd > 0
  AND :refund_vnd <= captured_vnd
                    - confirmed_refund_vnd
                    - reserved_refund_vnd;
```

Monetary columns must have appropriate value domains and constraints, non-null and non-negative in the model. `refund_vnd`, tenant, and source payment must match the checked proposal, not be taken directly from arbitrary client fields.

Proceed only when `affectedRows = 1`. If writing the state or approval evidence fails, roll back the budget reservation as well. If the update result is 0, do not report approved and do not retry with an unconditional statement.

This is one part of the approval operation, not an SQL statement replacing authorization. If the permission source resides in an external system, freshness and revocation effectiveness must be clearly specified; local transactions do not automatically lock external permission data.

### 8.4. External execution requires durable intent and idempotency

The worker uses a service identity to pick up `APPROVED` proposals, checks that execution conditions still apply, and dispatches the command with a stable identifier. It retains links to the maker, approver, and accepted version.

An API idempotency key helps identify retries of the same staff command. A business key on the refund intent protects against creating multiple executions for the same proposal even when calls use different keys. Provider-side effects also need appropriate deduplication or lookup protocols.

Timeout does not prove money was not refunded. Do not move the proposal back to a state allowing new execution merely because no response was received. Keep the unknown state and reconcile using the stored identifier.

## 9. Acting on behalf of customers and impersonation

### 9.1. Supporting a customer does not mean becoming the customer in all contexts

We can distinguish:

- **Support view:** staff views permitted data to answer questions.
- **Scoped acting on behalf:** staff uses a granted function, such as creating an address change proposal.
- **Impersonation:** the system permits entering a mode carrying another user's context under a separate policy.

Do not use a single button or single flag to unlock all capabilities of both staff and customer. Effective permissions must be constrained by the support/delegation mode, staff authority, and object policy. If business rules require customer consent, that condition must also be verified separately.

### 9.2. Retaining both the actor and the represented party

Example evidence that can be recorded:

```text
initiatedByStaffAccount = S-17
initiatedByPerson = P-08
representedCustomer = C-42 if mode is genuinely representation
affectedCustomer = C-42
mode = SUPPORT_ACTION or IMPERSONATION per model
action = REQUEST_REFUND
target = R-205
```

A direct support action on a customer record is not necessarily impersonation; use accurate mode names. What must be preserved is not losing who actually made the decision and not wrongly attributing responsibility to the customer.

Representation mode must not cause self-approval checks to compare the approver against the customer and miss the staff member who created it. The representation chain and initiating human identity must be included in separation-of-duties rules.

### 9.3. Operations to prohibit or route through separate flows

Depending on risk, the system may prohibit impersonation from performing financial approvals, changing security credentials, creating long-lived delegations, or changing value destinations. If a legitimate need exists, an explicitly authorized staff operation preserving corresponding evidence is required.

Do not let staff obtain customer passwords or secrets to provide support. A controlled representation model preserves action provenance without turning customer identities into shared accounts.

## 10. Permission lifecycle, temporary privileges, and revocation effectiveness

### 10.1. When staff change roles, permissions must also change

Permissions may depend on active employment, assigned unit, shift, case assignment, and grant duration. When any of these conditions changes, the system must handle sessions, permission caches, and related call paths per policy.

A valid token signature does not automatically prove every permission attribute inside remains fresh. Choose acceptable mechanisms and revocation latencies for each group of operations, especially when limits or approval authorities are reduced.

### 10.2. Temporary privileges need specific scope

A time-bounded privilege elevation should specify the recipient, action, tenant, object or case group, limit, duration, and granting decision. When the duration ends, new commands must not continue using that privilege per defined policy.

Do not turn "15-minute elevation" into system-wide admin rights if the need is only to approve one case. Staff self-selecting duration or scope must not exceed the accepted grant decision.

If revocation must take effect before any unfinished decision, an appropriate synchronization mechanism is needed, such as permission versioning or checking against a coordinatable data source. Reading permissions once from a cache does not guarantee that strong condition.

### 10.3. Distinguish current call permission from completed business decisions

A valid approval at 10:00 may create a durable decision that a worker executes at 10:05. Reusing the approver's token to run the job should not be assumed.

Policy must specify whether an approved decision remains valid when the approver's shift ends, permissions are revoked, or they are suspended. Depending on the business, completed decisions may be kept, require re-approval, or freeze unexecuted batches.

Workers use a service identity and verify decision validity per that rule. Old approval evidence does not allow staff to create new commands, nor does personal session expiration automatically require canceling all committed work.

## 11. Bulk operations and services running on behalf of staff

### 11.1. One button click can create thousands of decisions

Permission to approve one case does not automatically include permission to select all cases and bulk approve. Object count, total value, organizational scope, processing time, and partial outcome controls must be considered.

If staff approve a fixed set, a manifest containing object IDs, versions, amounts or critical data, and totals to confirm can be stored. A query like "all cases matching filter" could return new objects when the job runs; those new objects should not implicitly be treated as approved with the initial set.

For lists with duplicate rows, normalize or reject per contract. Do not let the same proposal appear twice and create two budget reservations or two refund instructions.

### 11.2. Policy must be applied at the appropriate unit of work

A batch may contain proposals created by multiple people. Approvers must still not approve rows they created themselves. Objects outside the tenant or out-of-scope cases must not become valid simply by sitting among permitted rows.

If business logic requires an aggregate limit for the entire batch, that total must be checked; per-row limits cannot substitute. Conversely, a single batch-level approval does not implicitly validate a row with the wrong creator or wrong state.

The processing contract must be explicitly stated:

- **All or nothing:** commit only when every required element succeeds, within feasible transaction bounds.
- **Partial success:** each unit has its own outcome and identifier; the summary must not report all succeeded when some rows were rejected.

Large batches often require splitting work within bounds. Regardless of how it is split, there must still be consistent boundaries for each invariant and non-duplicating retry handling.

### 11.3. Jobs must not lose the source of authority

A job dispatch message should link:

```text
jobId and per-row operation identifier
initiator: accountId + personId
approver and applied decision
tenant, purpose, and accepted object set
content / manifest version
policy or permission version needed for traceability
```

This data must come from a trusted intake flow and be protected in transit/at rest. Merely having an `initiatedBy` field in a message sent by an arbitrary party is insufficient to prove authorization.

The worker authenticates with a service identity, checks the task matches its capabilities, and applies business decisions per defined validity policy. Do not assign the user as `SYSTEM` and drop all checks; also do not store long-lived personal tokens just so jobs can impersonate staff.

Concurrency and queue limits prevent one batch operation from starving other groups. Canceling a job must distinguish not-yet-started parts from already-effected or unknown parts; do not reset everything to "unprocessed" to re-run.

## 12. Exceptions and emergency handling privileges

### 12.1. Exceptions are a modeled capability

The business may need to reassign a case to a backup, freeze a refund, or remediate an error state. Those needs should have dedicated actions and policies.

A request like the following is not a complete authorization model:

```json
{
  "refundId": "R-205",
  "force": true,
  "skipApproval": true
}
```

The client can send these flags arbitrarily. If a valid special action exists, the server must check the special capability, scope, applicability conditions, and corresponding evidence; do not let field names decide authorization.

### 12.2. Break-glass should not become default authority

**Break-glass** is a mechanism for using special privileges in defined situations, typically bounded in scope and time with appropriate oversight. The design must answer:

- Who can activate it, on what basis, and for which objects?
- Which special actions are permitted; which conditions must still hold?
- What are the duration, limits, and how does the privilege terminate?
- What evidence is mandatory and who reviews it afterward?

For example, reassigning to another valid approver allows the workflow to continue while keeping separation of duties. That differs from setting a proposal to `SUCCEEDED` without refund evidence.

In this lesson's policy, special privileges do not automatically permit refunding beyond captured amounts, arbitrarily changing payout destinations, or turning unknown outcomes into failures. If the product needs to alter a policy, that must be a designed decision applied via a dedicated flow, not an `if admin then allow` branch.

### 12.3. Direct operational tools are also in the threat model

If staff can use another tool to write SQL or edit data directly, service-layer conditions can be bypassed. Those infrastructure privileges must be identified, restricted in who holds them, and governed by appropriate change/reconciliation procedures.

Application-level checks alone cannot prove safety against someone holding arbitrary privileges to edit both data and history. Protection boundaries must be stated explicitly, and underlying administrative privileges must be controlled according to their actual capabilities.

## 13. Accountability evidence and abuse detection

### 13.1. Application logs must preserve decision context

The OWASP Logging Cheat Sheet emphasizes timestamp, location, subject, and action details, including privileged activities. For staff operators, the staff identity and the affected object must be kept separate to accurately assign accountability. [Source: OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Evidence for a refund approval decision may contain:

```text
eventId, operationId, correlationId
actorAccountId, actorPersonId
representedSubjectId if represented
affectedCustomerId, tenantId, caseId
refundId, originalPaymentReference
action, outcome, reasonCode
contentVersion, amountVnd
stateBefore, stateAfter
authorityReference, policyVersion
approvedByAccountId, approvedByPersonId if applicable
executedByService if executed
occurredAt
```

It is not necessary to duplicate all data into every log. Protected evidence records or snapshots can be referenced. What matters is linking maker, checker, executing service, and business outcome without relying on a mutable display name.

### 13.2. Successes and rejected attempts are recorded differently

Mandatory evidence for committed changes should be stored consistently with that change, such as a history record or outbox in the same transaction. If mandatory evidence cannot be stored, a sensitive decision should not be reported as accepted.

Traces of rejected attempts need a mechanism that persists when the business transaction rolls back. Do not log success before commit and let a rollback create the false impression that money was refunded.

Restrict read, edit, or delete permissions on evidence. Staff permitted to handle refunds are not implicitly permitted to edit approval history. Free-text reason fields must be handled safely when logging so content cannot be misinterpreted as a forged record.

Do not log passwords, session tokens, integration secrets, or unnecessary sensitive payment data. Auditability does not require storing entire payloads at every step.

### 13.3. Useful business-level signals

The following can be monitored:

- Staff repeatedly accessing outside their tenant or assigned cases.
- Multiple proposals right below limits or one large request split into small pieces.
- A pair of people frequently making–checking for each other with unusual concentration.
- Changing contents right before approval, repeated reassignments, or attempting to use representation mode to approve.
- Sudden spikes in batches, data exports, temporary privileges, or emergency actions.
- One proposal having multiple execution intents, or multiple external refund references inconsistent with the model.

Anomalous signals are grounds for investigation, not automatic proof of fraud. Assignment context, workload, and evidence must be combined. Preventive controls must still block invalid requests before side effects occur.

## 14. Testing the actor with over-privilege scenarios

### 14.1. Test matrix

| Scenario | Business outcome to observe |
| --- | --- |
| Support staff calls approval API directly even though UI lacks the button | Rejected if lacking approval capability; no state change or fund reservation |
| Staff tampers with `staffId` or `approvedBy` in JSON | Cannot forge identity or approval evidence |
| Staff in tenant A uses a proposal ID from tenant B | Cannot read or modify out-of-scope object |
| Right tenant but wrong assigned case | Rejected per object scope |
| Maker uses a second account of the same human to approve | Separation-of-duties check still blocks |
| Staff creates on behalf of customer then self-approves | Does not mistake customer for actual maker to allow self-approval |
| Creating proposal over creation limit or approving over approval limit | Rejected at exact capability; adding an unrelated role does not unlock permission |
| Approving version 7 while content is already 8 | Requires re-review; does not auto-approve new version |
| Two proposals compete for remaining funds | Sum of refunded plus reserved does not exceed budget |
| Resending same proposal via two different idempotency keys | Does not create two refund intents or two reservations |
| Same idempotency key with changed content | Rejected due to altered request meaning |
| Temporary privilege just expired at decision time | Not usable further per defined time contract |
| Privilege revoked while session or cache remains | Behavior meets committed revocation policy; does not assume old tokens stay authorized forever |
| Permission source errors or missing required attributes | Controlled rejection or deferral, no default allow |
| Batch has out-of-scope rows or rows self-created by approver | Each row or entire batch handled per contract; checks not skipped due to batch-level pass |
| Job runs after staff session ends | Uses service identity and decision validity rules, does not fake using old session |
| User sends `force=true` or modifies elevation duration | Does not activate unauthorized exceptions |
| Provider already refunded but response lost | Keeps unknown state, reconciles same intent, does not auto-refund more |
| Recording approval evidence fails | Does not commit a sensitive decision lacking mandatory evidence |
| Operations staff tries editing or deleting own history | Restricted per evidence governance permissions, with appropriate trail |

Every case rejected before mutation must additionally verify state, budget, outbox, and external provider call counts. A correct error code that still dispatched an external refund instruction remains a violation.

### 14.2. Test layers and proof limits

**Unit tests** fit actor decision tables: account/person, representation mode, case, limits, expiration, and version. Pass fixed times to check right before, exactly at, and after authority expiration.

**Integration tests with permission sources and database** verify identity mapping, permission data freshness, transactions, constraints, and concurrency. For two approvals sharing a budget, use independent transactions and synchronization points to construct the execution schedule under test.

**API, batch, and worker tests** verify all entry points preserve subject context and go through policy enforcement points. Do not test only the main endpoint and assume internal tools behave identically.

**Recovery tests** simulate lost responses, worker restarts, duplicate events, and permission changes between steps. Compare outcomes against the chosen decision-validity contract; do not rely on a vague assumption that "permissions must remain" at all times.

The scenarios above are a test specification for this lesson, not a report that any specific system has run and passed them.

## 15. Staff operator profile template for a new feature

Before adding a staff feature, the following profile can be completed:

```text
Subject:
  Which staff member, which account, which person?
  Is there a service identity or represented person?

Work objective:
  What do they need to do, for whom, on which asset or right?

Capabilities and scope:
  View / propose / edit / approve / cancel / execute / handle exceptions.
  Which tenant, unit, case, limits, and durations?

Trusted sources:
  Where are identity, assignment relationships, permissions, and state fetched from?
  What freshness and revocation effectiveness are guaranteed?

Business conditions:
  State, version, critical data, budget, and value destination.
  Which rules still apply when acting as staff or holding high privilege?

Separation of duties:
  Who may create, who may approve, who may grant, and who may execute?
  Which identifier prevents the same person from holding conflicting roles?

Consistency and retries:
  Which changes does the transaction protect?
  What are the API key, business key, and external effect identifier?

Representation, batch, and background work:
  How is operation provenance preserved?
  Under what policy do decisions used later remain valid?

Evidence and testing:
  How can we explain who decided what for which object?
  Which over-privilege scenarios must be blocked with zero side effects?
```

A thoroughly modeled staff operator is **an accountable identity exercising a bounded capability on a specific object under defined conditions**. That model enables internal tools to serve necessary work while preserving business invariants in the face of mistakes, compromised accounts, or abusive behavior.
