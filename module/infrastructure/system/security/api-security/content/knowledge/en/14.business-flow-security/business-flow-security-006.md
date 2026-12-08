# Approval, Separation of Duties, and Four-Eyes

An authenticated request with sufficient permissions to call an endpoint can still pose a risk if it performs a critical action without independent verification. For example, an employee creates a money transfer instruction and then self-approves it; the person creating a supplier account simultaneously self-confirms that account; or an administrator alters a limit and applies the change within the same session.

For high-impact actions, APIs must protect the entire **business flow** rather than just individual requests. Approval, separation of duties (SoD), and the four-eyes principle (two-person review) help ensure one person cannot unilaterally initiate and complete an entire sensitive action. These controls must be enforced on the server and bound to the exact approved content, current state, and actor identity.

## 1. Why can a valid endpoint still create an erroneous transaction?

Suppose an API provides:

```http
POST /api/v1/transfers
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "sourceAccountId": "ACC-100",
  "destinationAccountId": "ACC-900",
  "amount": 500000000,
  "currency": "VND"
}
```

The caller may hold permission to create transfer instructions and the request may be valid in data types, balance, and accounts. Yet if the system immediately transfers the money after this request, a compromised account or a single employee authorized to create instructions could cause severe damage without a second person reviewing it.

The issue lies in the process: who can create requests, who can view and approve them, who can execute them, what content was approved, and whether content was modified after approval. Checking `hasAuthority('transfer:create')` at the controller does not fully answer these questions.

Actions commonly requiring flow-level controls include:

- Money transfers, refunds, balance adjustments, or changing credit limits.
- Modifying payout account details, suppliers, or payment information.
- Granting or revoking administrative rights, changing roles, and access policies.
- Approving large orders, special discounts, contracts, or disbursements.
- Exporting sensitive data, bulk deleting data, or modifying production configurations.
- Unlocking accounts, clearing risk flags, or changing control states.

Not every operation needs four-eyes review. Control levels must be based on value, reversibility, sensitivity, internal policies, and consequences if one person or one credential is compromised.

## 2. What are approval, SoD, and four-eyes?

The three concepts are related but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Approval | An authorized subject reviews and decides to allow or reject a request | Manager approves an expense |
| Separation of duties (SoD) | Dividing critical steps or permissions across different roles/subjects to reduce the chance of one person controlling the whole process | Supplier creator cannot self-approve that supplier |
| Four-eyes principle | An action requires at least two independent people to participate in review/approval per policy | Instruction creator and another person confirm a transfer |

Four-eyes is a form of SoD control. An SoD workflow can involve more than two roles, such as requester, approver, executor, and auditor. A four-eyes workflow may only require two independent approvers, though for some business processes, the creator and executor must also be separate subjects.

**Clicking a button twice is not four-eyes.** Two requests from the same account, two sessions of the same person, or two API calls under the same identity all represent a single principal. The system must verify two independent identities according to organizational policy.

## 3. Defining roles and duty boundaries

Before designing endpoints, describe the roles in the process. A payment flow might have:

| Role | Responsibility | Permissions to restrict |
|---|---|---|
| Maker / Requester | Creates and submits requests | Cannot self-approve their own requests |
| Checker / Approver | Reviews content and decides | Approves only within granted limits, scope, and transaction types |
| Executor | Performs action after sufficient approval | Executes only requests in a valid state |
| Auditor | Reviews history and evidence | Typically read-only on audits, cannot alter recorded decisions |

A small organization might allow one person to act as both approver and executor in certain cases. However, policy must explicitly state which roles must remain separate. For high-risk transactions, maker, checker, and executor may be required to be three distinct people.

SoD can be enforced at multiple levels:

- **By person:** the same person cannot create and approve the same request.
- **By role:** a single role cannot hold two conflicting permissions within the same workflow.
- **By resource:** approvers only handle requests belonging to units, tenants, or accounts they manage.
- **By threshold:** approvers may only approve up to a specific value or a specific transaction group.
- **By stage:** the person performing one step cannot self-confirm the subsequent step.

Do not check role names alone. A user may hold multiple roles, receive temporary delegations, or belong to multiple groups. Policies must evaluate full effective permissions and duty conflicts at decision time.

## 4. Designing workflows with explicit states

An approval workflow should be modeled with a state machine. Example:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: submit
    PENDING_APPROVAL --> REJECTED: reject
    PENDING_APPROVAL --> APPROVED: quorum reached
    PENDING_APPROVAL --> CANCELLED: requester cancels if policy allows
    PENDING_APPROVAL --> EXPIRED: approval deadline passed
    APPROVED --> EXECUTING: executor claims
    EXECUTING --> COMPLETED: action confirmed
    EXECUTING --> FAILED: execution failed
    FAILED --> APPROVED: retry allowed by policy
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    COMPLETED --> [*]
```

These states are examples; real systems may need `ON_HOLD`, `NEEDS_REVISION`, `PARTIALLY_APPROVED`, or other states. What matters is that each state transition defines:

- Actors permitted to perform it.
- Valid source states.
- Business conditions and SoD conditions.
- Data to validate before transitioning.
- Audit events to record.
- Rules for retries, timeouts, cancellations, and error handling.

Do not let clients arbitrarily update `status` via a generic endpoint such as:

```http
PATCH /api/v1/transfers/123

{ "status": "APPROVED" }
```

Instead, provide business-meaningful command endpoints such as `POST /transfers/{id}/submit`, `POST /transfers/{id}/approvals`, or `POST /transfers/{id}/cancel`. The server determines the next state after evaluating policy and conditions.

## 5. Approvals must bind to the exact approved content

A serious flaw occurs when an approver approves a preview, and the request is subsequently modified before execution. In that case, audits show an approval existed, yet the executed content differs from what was viewed.

Example:

1. Maker submits a 5 million VND transfer to account A.
2. Approver views and approves that instruction.
3. An update API changes the recipient account to B and the amount to 500 million VND.
4. Executor executes the new content using the old approval.

To prevent this flaw, approval must bind to an immutable version of the request. You can store:

- `request_id` and `request_version`.
- A snapshot or canonical representation of business-significant fields.
- A hash of the normalized content, e.g., `payload_hash`.
- Approver, decision, timestamp, and reason.
- Policy/threshold applied at approval time.

Hashes must be computed server-side from normalized data; never trust client-submitted hashes. Approvers must view the exact content the server will execute. If any critical field changes after submission, the system must increment the version, invalidate prior approvals, and require re-submission/re-approval.

Fields commonly needing binding include beneficiary, source/destination accounts, amount, currency, purpose, duration, terms, granted permissions, and resource scope. Do not hash only part of the payload if omitted fields can change the transaction's meaning.

### Canonicalization and hashing

Hashes are only stable if data is normalized consistently. Rules must specify handling of field ordering, decimals, timezones, Unicode, nulls, arrays, and default fields. The normalized snapshot can be stored alongside the hash for comparison and auditing.

Do not rely on arbitrary JSON serialization across multiple application versions as the sole canonical source if ordering or representation can vary. Define a schema/version for snapshots, normalize via clear rules, and re-verify the hash before execution.

## 6. Rules for approver independence

A four-eyes decision must define what constitutes two independent people. At a minimum, requester and approver must be two distinct principals by authenticated identity. Under stricter policies, checks may also require:

- Not the same `user_id` or underlying identity in the SSO system.
- Not the same service account or shared account.
- Not on a conflict-of-interest list or controlled by the same owner.
- The approver is not the person who created/last modified the data being approved.
- Not using an emergency admin account to both create and self-approve.

Two independent humans cannot be proven merely by two usernames if one person controls both accounts. For high-risk workflows, strong identity policies, MFA, privileged account management, and auditing are required. Detecting the same device or same IP can be a supplementary signal, though it should not automatically serve as sole proof since multiple people may share a network or managed device.

### Approver must hold authority on the specific request

Not everyone with an `APPROVER` role is authorized to approve every request. Check:

- Tenant, unit, project, or account within their management scope.
- Granted business type and action type.
- Monetary limits or risk level.
- Request status and approval deadline.
- Duty conflicts with requester, editor, beneficiary, or executor.
- Account status, effective permissions, and step-up authentication if needed.

Approver permissions should be evaluated at decision time. If permissions were revoked, the account locked, or the approver no longer belongs to the managing unit, new decisions must be rejected per policy. For previously recorded approvals, the organization must explicitly define when re-evaluation is required upon permission or role changes.

## 7. Quorum and approval thresholds

Some transactions require only one independent approver; large or sensitive transactions may require two or more. Quorum is the count or combination of decisions needed for a workflow to transition to approved.

Example:

| Transaction value | Illustrative condition |
|---|---|
| Up to 10 million VND | One approver different from requester |
| Over 10 to 100 million VND | One manager within the right unit |
| Over 100 to 500 million VND | Two independent approvers, including one finance manager |
| Over 500 million VND | Two independent approvers and one higher-tier control approver |

These numbers are illustrative only. Actual thresholds must be defined by the organization and business regulations. Policy must specify how value is calculated: per transaction, cumulative related value within a window, cumulative instructions to the same beneficiary, or total split transactions.

If evaluating only individual requests, attackers can split a large sum into smaller amounts to evade thresholds. Related transactions can be detected and aggregated by account, beneficiary, requester, time, or purpose; aggregation must rely on transparent business rules.

Quorums must also handle conflicting decisions. For instance, if one person approves and one rejects, is the request rejected immediately, escalated to an arbitrator, or moved to a review state? Do not let naive counting logic accidentally allow an approval to override a rejection against policy.

## 8. Separating permissions to create, approve, edit, cancel, and execute

A permission matrix helps uncover duty conflicts before implementation:

| Action | Maker | Approver | Executor | Auditor |
|---|---:|---:|---:|---:|
| Create draft | Yes | Per policy | No | No |
| Submit request | Yes | No | No | No |
| View pending content | Yes | Yes within scope | Yes when executing | Yes per read rights |
| Approve/reject | No on own requests | Yes | No if policy separates | No |
| Edit content after submission | Via return/cancel flow | Do not edit on maker's behalf | No | No |
| Execute | No | No | Yes once conditions met | No |
| View audit | Within scope | Within scope | Within scope | Yes |

This is a sample matrix, not a mandatory default for all organizations. Some processes allow approvers to also execute, but requesters must never self-approve when policy requires independence.

In particular, separate **edit** rights after submission. If an approver can directly alter the amount or beneficiary, the approval decision no longer reflects the original content. If edits are needed, return the request to the maker or create a new version requiring re-approval.

## 9. Designing APIs for approval workflows

A controllable API can separate commands per step:

```http
POST /api/v1/transfers
POST /api/v1/transfers/{id}/submit
GET  /api/v1/approvals/pending
GET  /api/v1/transfers/{id}/approval-view
POST /api/v1/transfers/{id}/approvals
POST /api/v1/transfers/{id}/reject
POST /api/v1/transfers/{id}/cancel
POST /api/v1/transfers/{id}/execute
GET  /api/v1/transfers/{id}/audit
```

Endpoints must be protected individually:

- `POST /transfers`: requires creation scope and rights on source account, beneficiary, and tenant.
- `POST /submit`: only maker or valid delegate can submit drafts; server freezes the version submitted for approval.
- `GET /approval-view`: only eligible approvers see full required details; sensitive data is masked by role.
- `POST /approvals`: actor is taken from security context; body contains only decision, reason, and the version/ETag the approver viewed.
- `POST /reject`: requires a reason per policy and logs an audit.
- `POST /cancel`: only actors permitted to cancel in valid states and timing.
- `POST /execute`: only authorized executors or workers; re-checks quorum, version, expiry, and state before side effects.
- `GET /audit`: only roles permitted to view history; disallow modifying/deleting audit events.

Example approval body:

```http
POST /api/v1/transfers/7f12/approvals HTTP/1.1
Authorization: Bearer <approver-token>
If-Match: "transfer-version-4"
Idempotency-Key: 3a7d...
Content-Type: application/json

{
  "decision": "APPROVE",
  "comment": "Verified supporting documents and beneficiary details"
}
```

Do not accept `approverId` from the body. The server derives the actor from authenticated identity. `If-Match` or a version field in the command ensures the approver decides on the version they viewed. `Idempotency-Key` prevents double recording from client retries; the server must still validate which payload and lock scope the key applies to.

## 10. Example data model

A simple model can separate requests, snapshots, approvals, and audits:

```sql
CREATE TABLE approval_requests (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    requester_id UUID NOT NULL,
    request_type VARCHAR(60) NOT NULL,
    status VARCHAR(30) NOT NULL,
    version BIGINT NOT NULL,
    payload_snapshot JSONB NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    submitted_at TIMESTAMPTZ,
    approval_deadline TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE approval_decisions (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES approval_requests(id),
    request_version BIGINT NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    approver_id UUID NOT NULL,
    decision VARCHAR(20) NOT NULL,
    comment TEXT,
    decided_at TIMESTAMPTZ NOT NULL,
    UNIQUE (request_id, request_version, approver_id)
);

CREATE TABLE approval_audit_events (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL,
    actor_id UUID NOT NULL,
    actor_type VARCHAR(30) NOT NULL,
    event_type VARCHAR(60) NOT NULL,
    request_version BIGINT,
    payload_hash VARCHAR(128),
    occurred_at TIMESTAMPTZ NOT NULL,
    metadata JSONB NOT NULL
);
```

The schema above is illustrative. Production systems need appropriate foreign keys, indexes, retention, tenant isolation, enum/check constraints, versioning, and database access permissions. If supporting multiple stages or quorum types, policy, approval stage, approver eligibility, and approval requirement tables can be separated. Audits should be stored in an append-only manner or with appropriate integrity controls.

The unique constraint stops a single approver from recording multiple decisions for the same request version. It does not guarantee two distinct approvers on its own; the service must still verify distinct principals and policy. Also handle cases where one person has multiple accounts or is represented via multiple identities.

## 11. Example approval handling in Spring Boot

The code below illustrates core checks. Repositories can use pessimistic or optimistic locking depending on load and data model:

```java
@Transactional
public ApprovalResult approve(
        UUID requestId,
        long expectedVersion,
        ApproveCommand command,
        Actor actor) {

    ApprovalRequest request = requestRepository.findByIdForUpdate(requestId)
        .orElseThrow(() -> new EntityNotFoundException("Request not found"));

    if (request.status() != ApprovalStatus.PENDING_APPROVAL) {
        throw new IllegalStateException("Request is not awaiting approval");
    }

    if (request.version() != expectedVersion) {
        throw new OptimisticLockingFailureException("Request version changed");
    }

    if (request.requesterId().equals(actor.userId())) {
        throw new AccessDeniedException("Requester cannot approve own request");
    }

    approvalPolicy.requireEligibleApprover(actor, request);

    if (decisionRepository.existsByRequestAndVersionAndApprover(
            requestId, request.version(), actor.userId())) {
        throw new IllegalStateException("Decision already recorded");
    }

    decisionRepository.save(ApprovalDecision.approve(
        request.id(), request.version(), request.payloadHash(),
        actor.userId(), command.comment(), clock.instant()));

    ApprovalProgress progress = approvalPolicy.evaluateQuorum(request);
    if (progress.isSatisfied()) {
        request.markApproved(clock.instant());
    }

    auditRepository.append(ApprovalAuditEvent.approved(
        request.id(), actor.userId(), request.version(),
        request.payloadHash(), clock.instant()));

    return ApprovalResult.from(request, progress);
}
```

This is a skeleton example, not a complete ready-to-compile service class. Ensure `findByIdForUpdate` genuinely locks the right row inside the transaction; `approvalPolicy` checks tenant, business type, limits, effective permissions, and SoD conflicts; saving the decision and updating status occur atomically. If using optimistic locking, handle conflicts and instruct the client to reload the new version.

Do not use `requesterId` or `approverId` sent by the client to decide SoD. `Actor` must be constructed from the security context after verifying tokens or sessions. For organizations needing to prevent one person using multiple accounts, policy must map back to a centrally managed root identity.

## 12. Preventing post-approval modification and TOCTOU

TOCTOU (Time-of-check to time-of-use) occurs when the system checks a condition at one point in time yet uses data at a later point, during which the data may have changed. Approval workflows face this risk if:

- The approver checks payload version 4 yet the executor loads version 5.
- The approver's limits or permissions change after approval.
- The source account is locked or has insufficient balance before execution.
- The beneficiary is placed on a blocklist after approval.
- Two executors concurrently claim the same request.

Before executing, the server must re-verify mutable conditions and bind the action to the exact approved version/hash. If content changed, the approval is no longer valid. If business conditions changed, policy must decide whether the request needs re-approval, is rejected, or moves to a review state.

Not every condition needs to stay unchanged from approval to execution. For example, balance can be re-checked at execution time instead of forcing re-approval just because another transaction altered the balance. Distinguish **approved data** (beneficiary, amount, purpose) from conditions that **must still hold at execution** (account active, balance, sanctions status). Both must be clearly defined.

## 13. Executing once with business effectiveness

An executor might send an execution request and time out before receiving a response. If retries create a second side effect, the system could transfer money or dispatch instructions multiple times. Design idempotency and execution states.

A workflow can:

1. Lock or claim the `APPROVED` request via a conditional update.
2. Re-verify approval quorum, version/hash, deadline, account state, and required policies.
3. Record a unique `execution_id` or idempotency key for the business operation.
4. Send the command to the target system using the same idempotency key.
5. Save the outcome and transition state to `COMPLETED` or `FAILED` based on verified results.
6. On retry, look up the result by execution ID and create no new side effects for the same operation.

If calling external systems in the same flow, local database transactions cannot guarantee atomicity with external systems. Transactional outboxes, sagas, or provider idempotency mechanisms can be used. Explicitly handle unknown-outcome timeouts, late callbacks, duplicate callbacks, and reconciliation states.

## 14. Expiry, timeouts, rejections, and cancellations

Approvals need expiration times to prevent requests from waiting indefinitely or getting approved after context goes stale. A request can expire when:

- Past `approval_deadline`.
- Referenced data or quotes have expired.
- The requester is locked or no longer holds execution permissions.
- The beneficiary, account, or resource is no longer valid.
- Policy requires re-submission after a period.

Expiration should not be merely a display label. The server must reject approvals and executions after the deadline, even if a background job has not yet updated the status to `EXPIRED`. Time is checked against a trusted server clock and stored in UTC.

Rejections must record actor, timestamp, and reason per policy. Cancellations must define who can cancel and in which states. Once executed, `CANCELLED` cannot be treated as erasing traces; if reversing a transaction is necessary, create a compensating operation or reversal with its own approval.

## 15. Delegation, absence, and substitute approvers

In real operations, approvers may go on leave or transfer units. Systems can support delegation, yet delegated authority must be governed like a time-bounded policy:

- The delegator must hold permission to delegate.
- The delegate must qualify for the transaction type and threshold.
- Scope, start/end timeframe, and reason must be recorded.
- Delegation must not bypass SoD, e.g., a requester delegating to themselves via another account.
- Audits must record both the actual decision-maker and the delegator.
- When delegation expires or is revoked, new decisions must be rejected.

Do not automatically route all pending approvals to a shared admin account. For sensitive transactions, assigning specific approvers and step-up authentication may be required.

## 16. Break-glass and emergency approvals

Some incidents require faster action than normal procedures, such as locking a compromised credential or stopping a fraudulent transaction. Break-glass is a tightly bounded emergency access/control mechanism, not a standing admin role to bypass all controls.

A break-glass policy should specify:

- Which scenarios trigger it and who has authority.
- Separate privileged identities, MFA, or step-up authentication.
- Action scope and temporary permission duration.
- Mandatory justification and ticket/incident reference.
- Immutable audit logging and immediate alerts.
- Independent post-incident review within a defined timeframe.
- Revoking emergency permissions once the incident is resolved.

If a second approval cannot occur prior to action due to urgency, a mandatory post-event review process and blast-radius limits are required. Never use break-glass for routine transactions or to legitimize someone self-approving their own request.

## 17. Audit trail and approval evidence

Audits must answer who created the request, who edited it, who submitted it, who viewed it, who approved or rejected it, which content version was approved, who executed it, and what the final outcome was. A useful audit record typically includes:

- Request ID, tenant, business type, and version.
- Actor ID, actor type, service/client identity, and role at the time of action.
- Action, decision, timestamp, and reason.
- Approved payload hash/snapshot reference.
- Approval policy/version, required quorum, and accumulated approvals.
- Request ID, correlation ID, execution ID, and target system outcome.
- Step-up authentication metadata used, without storing OTPs, passwords, or tokens.

Audit events should be append-only, protected from edit/delete permissions, and retained appropriately. For high-integrity requirements, hash chaining, signatures, or tamper-resistant storage can be used. Avoid logging full sensitive payloads if secure snapshots or immutable references suffice; govern audit access as sensitive data.

## 18. Testing approvals and SoD

Testing must include valid paths and deliberate attempts to break ordering or roles:

| Test category | Scenario |
|---|---|
| Self-approval | Requester submits an approval for their own request |
| Identity independence | Two requests use the same user, same root identity, or same service account |
| Role conflict | User holds conflicting roles or approver is outside the managing unit |
| Scope/limit | Approver approves wrong tenant, wrong business type, or exceeds threshold |
| Quorum | Single approval insufficient; two approvers share identity; conflicting approval and rejection |
| Payload binding | Modifying amount, beneficiary, tenant, or critical field after one person approved |
| Version race | Two approvers submit decisions concurrently on the same version |
| State transition | Approving before submit, executing before quorum, canceling after completion |
| Expiry | Approving or executing right after deadline; expiry job runs late |
| Replay/idempotency | Resending approval, execute, or external system callbacks |
| Delegation | Expired delegation, out-of-scope delegation, or SoD bypass |
| Break-glass | Invoked without qualifying conditions, missing post-review, or permissions not revoked |
| Audit | Missing actor, mismatched version/hash, editing/deleting audits, or missing execution result |

Tests should verify response, workflow state, decision records, audits, and side effects. For example, a self-approval request returning `403` yet still inserting an approval record is a bug. A request rejected for payload hash mismatch yet still dispatching a payment instruction is also a critical flaw.

Include integration tests with multiple actors and tenants, concurrency tests for quorum and execution claiming, and retry tests when external systems time out. Policy changes require regression tests to avoid inadvertently expanding approver permissions.

## 19. Monitoring approval operations

Metrics and alerts to track:

- Rate of requests pending too long, rejected, or expired.
- Attempts by requesters to self-approve or approvers rejected due to SoD conflicts.
- Transactions exceeding thresholds, split transactions, or multiple requests to the same beneficiary.
- Approvers suddenly approving large volumes or approving outside normal hours/patterns.
- Payload/version changes after submission or invalidated approvals.
- Repeated execution retries, duplicate callbacks, or prolonged `EXECUTING` states.
- Use of break-glass, delegation, and changes to policies/quorums.

An anomaly does not automatically prove fraud. Combine work context, on-call schedules, staffing changes, and audits to investigate. Alerts should pinpoint request ID, actor, approver, version, and affected action, while omitting secrets from notification bodies.

## 20. Checklist for designing approval workflows

- [ ] Identify which actions need approval, SoD, or four-eyes based on risk.
- [ ] Separate maker, checker, executor, and auditor roles; clearly document duty conflicts.
- [ ] Model the workflow with explicit states and valid state transitions.
- [ ] Prevent clients from directly setting `APPROVED`, `EXECUTED`, or other internal states.
- [ ] Bind approvals to request ID, version, and server-generated payload hash/snapshot.
- [ ] Any critical change after submission invalidates prior approvals and requires re-approval.
- [ ] Derive actor from security context; never accept approver ID or role from request body.
- [ ] Verify requester differs from approver and check root identity where policy requires.
- [ ] Approver holds rights on the exact tenant, business type, object, and threshold.
- [ ] Quorum, conflicting decisions, deadlines, delegation, and cancellation are clearly defined.
- [ ] Execution re-checks state, version/hash, business conditions, and required permissions.
- [ ] Execution and callbacks have idempotency, anti-replay, and clear timeout handling.
- [ ] Break-glass has narrow scope, expiration, auditing, and independent post-review.
- [ ] Audit trail records actor, approver, version, payload hash, policy, and execution outcome.
- [ ] Tests cover self-approval, duplicate identities, payload mutation, race conditions, quorum, and side effects.
- [ ] Metrics/alerts cover anomalous approvals, overdue items, delegation, and break-glass.

## Conclusion

Approval, separation of duties, and four-eyes protect actions that one person or one credential should not unilaterally initiate, confirm, and finalize. For controls to be effective, APIs must model workflows with explicit states, separate maker/checker/executor duties, verify independent identities, scope approval rights by object and threshold, and bind decisions to the exact approved content version. Prior to execution, systems must re-verify critical conditions, prevent retries/replays, and maintain complete audit trails. Consequently, controls do not stop at an "Approve" button in the UI, but become server-enforced business rules end-to-end.
