# Administrator actor — Administrative subjects in business logic security

## 1. Administrative privileges must have scope and meaning

In the **Actor Model** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), an **administrator actor** is a subject assigned administrative capabilities: managing members, granting permissions, configuring policies, supporting customers, or handling exceptions.

"Administrator" should not be understood as an identity standing outside all business rules.

A staff member may need permission to lock accounts, yet not need permission to edit prices on approved orders. A tenant administrator may manage members of their own organization, yet must not view orders of another tenant. A support agent may need to view payment progress, yet must not self-create evidence of successful payment.

Administrative operations often have high impact because they can change:

- Who is permitted to act.
- Which policy is applied.
- Which data is considered correct.
- Which state is used to generate downstream effects.
- Which evidence survives for investigation.

Therefore, modeling administrators is a direct part of protecting business invariants. If regular APIs uphold the rules while administrative APIs allow arbitrarily setting `status`, `approvedBy`, or `price`, the entire system's guarantees still break.

The goal of this lesson is to determine what an administrator can do, on which objects, under what conditions, and what evidence explains that decision.

## 2. Identifying administrator types by actual responsibilities

All work should not be lumped into a single `ADMIN` role. One can start by classifying responsibilities as follows:

| Illustrative subject type | Capabilities that may be needed | Boundaries to preserve |
| --- | --- | --- |
| Tenant administrator | Manage members, groups, and configurations within the organization | Does not automatically have permissions across other tenants or all financial operations |
| Platform administrator | Manage tenant lifecycle, platform configurations | Platform control permissions do not implicitly grant operating on every order |
| Support staff | Look up incidents, support a specific case | Read permissions differ from write permissions; requires support scope |
| Exception approver | Approve refunds or adjustments within limits | Cannot self-approve own requests; approves exact content |
| Operations personnel | Run controlled recovery tasks or data fixes | Cannot edit directly to bypass invariants or erase trails |
| Administrative service subject | Execute commands already accepted by the system | Uses dedicated service identity, does not impersonate general users |

These are illustrative business roles, not a mandatory hierarchy. Within an organization, the same person may be assigned multiple responsibilities, yet the system must still enforce role-separation conditions for each operation.

Specifically, the **actor model in this lesson is a model of security subjects and capabilities**, not the concurrency programming model using actors and mailboxes.

### 2.1. Job titles do not determine permissions

Labels such as "team lead," "super admin," or "operations staff" are useful only when mapped to concrete capabilities.

Instead of:

```text
isAdmin(actor) -> allow all operations
```

describe:

```text
can(
    actor,
    action,
    resource,
    tenant,
    currentState,
    context
)
```

For example, the `member.invite` capability does not imply `refund.approve`; the `refund.request` capability does not imply `refund.execute`.

### 2.2. Technical privileges and business authority are two distinct scopes

A database account able to run `UPDATE` does not mean personnel using it are permitted to alter business state in arbitrary ways.

Similarly, an infrastructure management account does not automatically have authority to approve a transaction on behalf of a customer.

When technical write paths exist that bypass the application, they must be brought into the threat model and operational controls. Otherwise, constraints in the domain only protect part of the paths.

## 3. Which assets can an administrator affect?

| Asset | Valid administrative operations that may exist | Corresponding logic abuse methods |
| --- | --- | --- |
| Identity and membership | Invite users, lock sessions, change groups | Add a controlled account to a high-privilege group |
| Authorization | Grant or revoke a permission within scope | Self-grant a permission and use it for self-approval |
| Pricing and discount policies | Configure campaigns per workflow | Create exception pricing for ineligible objects |
| Approvals | Approve specific requests | Edit amount or recipient after approval |
| Refunds | Request or approve refundable portions | Bypass limits or refund multiple times |
| Object state | Lock, cancel, or recover via command | Force a terminal state to skip mandatory steps |
| Recovery data | Run a planned remediation | Delete or alter evidence to hide effects |
| Logs and decision history | Investigative lookups | Delete trails or record a fake actor |
| Integrations | Manage connection configurations | Change destination account or map wrong tenant |

Each capability should be analyzed with one question:

> If someone holding this capability acts mistakenly, has their account compromised, or targets the wrong object, which invariant can be broken?

Asking this way evaluates privileges by actual impact rather than merely by the number of accessible endpoints.

## 4. Four boundaries that must be kept separate

### 4.1. Identity authentication

The system must know which principal is calling. Identity must come from a trusted authentication mechanism, not an `adminId` field or arbitrary header self-declared by the client.

Stronger authentication can be an additional condition for a sensitive operation, yet does not automatically widen object permissions.

### 4.2. Permission to perform the action

The system checks whether the actor holds the corresponding capability, such as `refund.approve`, within the granted tenant, resource, and time scope.

A well-authenticated session lacking the appropriate permission must still be rejected.

### 4.3. Business conditions

Even when the actor has the permission, the command must still uphold rules:

```text
No self-approval.
Do not approve changed content.
Do not refund beyond remaining allowed limit.
Do not reuse expired decisions.
Do not create duplicate effects.
```

A line `if (isAdmin) return true` at the top of a policy easily makes this entire layer disappear.

### 4.4. Ability to impact infrastructure and data

Support tools, data-fix scripts, background jobs, and database accounts can all produce outcomes equivalent to administrative APIs.

Every impact path must be known. Special remediation paths may require a separate plan and verification mechanism, yet must not implicitly ignore data correctness merely because the runner holds technical privileges.

## 5. Running example: administrator handling manual refunds

### 5.1. Illustrative policy

Suppose a system has an exception refund flow:

1. An authorized person creates a refund request for a specific order.
2. Another sufficiently authorized person reviews and approves the exact amount, currency, order, and reason.
3. The system checks remaining limits and reserves capacity before executing.
4. A worker uses a service identity to dispatch the refund instruction.
5. The outcome is confirmed or kept in an undetermined state for reconciliation.

States can be modeled as follows:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Another authorized person approves
    REQUESTED --> REJECTED: Reject
    APPROVED --> DISPATCH_PENDING: Valid checks and reservation
    DISPATCH_PENDING --> SUCCEEDED: Success evidence present
    DISPATCH_PENDING --> FAILED: Final failure evidence present
    DISPATCH_PENDING --> UNKNOWN: Outcome undetermined
    UNKNOWN --> SUCCEEDED: Verification succeeds
    UNKNOWN --> FAILED: Verified final failure
```

The diagram is not the entire guarantee. Each edge needs appropriate permissions, guards, and concurrency mechanisms.

### 5.2. Invariants to preserve

```text
I1 — Scope:
Every decision applies to the right tenant, order, and refund request.

I2 — Separate creator and approver:
The accountable person for the request does not simultaneously self-approve that request,
under the trusted identity model managed by the system.

I3 — Exact content:
Approval binds to the exact requestRevision, amount, currency, and object.

I4 — Within limit:
refundConfirmed + refundReserved <= refundableLimit.

I5 — No duplicate effects:
Retries of the same command do not create an additional refund.

I6 — Evidenced:
SUCCEEDED is established only from appropriate evidence,
not from an arbitrary success flag entered by an administrator.
```

I2 requires defining "same person" clearly. Comparing two `accountId` values alone fails to detect one person using two accounts if the platform lacks trusted identity linking. For internal staff, a system-managed personnel identifier or accountable subject can be used.

A rule over known identities also does not automatically prevent two people from colluding. That is a limit that must be addressed further via permission controls, reviews, and investigative data.

### 5.3. Avoid APIs that directly edit outcomes

An API like:

```text
PATCH /admin/refunds/{id}
{
    "status": "SUCCEEDED",
    "approvedBy": "someone",
    "amount": 1000000
}
```

mixes request, decision, and actual outcome.

Express distinct intents instead:

```text
POST /admin/tenants/{tenantId}/refund-requests
POST /admin/tenants/{tenantId}/refund-requests/{id}/approve
POST /admin/tenants/{tenantId}/refund-requests/{id}/reject
```

The server determines the actor from the session, loads the object in scope, checks permissions, and records the decision. Success of the `approve` command does not mean money has been refunded.

## 6. Designing administrative permissions by capability and scope

### 6.1. Describing a sufficiently specific permission

A permission may require the following components:

```text
principal
action
tenantScope
resourceScope
conditions or limits
effective and expiration timestamps
grant source or delegation chain
```

Example:

```text
Staff A:
    action = refund.approve
    tenant = T1
    resourceScope = orders belonging to branch B
    limit = permitted cap in specified currency
    validity = granted time window
```

A well-named permission string without scope can create unexpectedly broad privileges.

Scope must be checked against authoritative data of the object. A tenant parameter in the URL or a `branchId` sent by the client does not prove the object belongs to that scope.

### 6.2. Separating request, approval, and execution permissions

Actions related to the same business flow do not necessarily belong to the same person:

| Capability | Meaning | Does not automatically entail |
| --- | --- | --- |
| `refund.request` | Create refund proposal | Approving or executing the proposal |
| `refund.approve` | Accept eligible content | Altering content after approval or reporting success on behalf of external systems |
| `refund.dispatch` | Send already-eligible command | Choosing a new amount |
| `refund.reconcile` | Verify and apply outcome per evidence | Arbitrarily adjusting balances to erase discrepancies |
| `role.assign` | Grant a permitted delegable permission set | Granting every permission existing in the platform |

Separating capabilities reduces the impact of an abused account. It still requires per-object guards and execution consistency.

### 6.3. Controlling permission grants to prevent indirect escalation

Someone with permission to assign roles should not be allowed to assign every role the system knows.

The rule can be:

```text
permission to grant is within the delegable set
AND granted scope does not exceed allowed scope
AND duration does not exceed allowed limit
AND role-separation conditions remain upheld
```

Someone holding a permission is not necessarily permitted to grant it to others. **Usage permission** and **delegation permission** are two distinct capabilities.

Nor should one merely compare a numeric `roleLevel`. Two roles can have different capabilities that do not form a simple high-low ordering.

An escalation path to test is:

```text
Administrator creates refund request.
-> self-grants approver role to another account they control.
-> uses that account to approve the request.
```

Preventing this path requires grant controls, accountable identity linking, and no-self-approval rules. A role flag at API call time does not solve the entire chain.

### 6.4. Revoking permissions and already-used permissions

Define what happens when a permission is revoked:

- Must unexecuted commands be re-checked?
- Can already-approved decisions continue to be used?
- How long are issued sessions or tokens still accepted?
- Which actions require current permission status instead of an old snapshot?

There is no single answer fitting every business flow. For queued commands, checking at the API and not re-evaluating can accidentally let stale permissions outlive policy.

If revocation must take effect immediately at the decision point, caching, permission versioning, or coordination with the permission source must satisfy that requirement.

## 7. Bringing trusted administrative context into code

### 7.1. Requests must not self-determine administrative identity

The body may contain `expectedRequestRevision` and an approval reason. Actor, permissions, allowed tenants, and authority expiration must be determined on the server.

The following Java snippet illustrates part of the baseline checks for an approval command: tenant-scoped permission, authentication-elevation expiration, state, revision, and separating requester from approver.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

final class AdministratorApprovalChecks {
    enum RequestState {
        REQUESTED, APPROVED, REJECTED, DISPATCH_PENDING,
        SUCCEEDED, FAILED, UNKNOWN
    }

    record ScopedPermission(
            String tenantId,
            String action,
            Instant expiresAt) {
        ScopedPermission {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(action);
            Objects.requireNonNull(expiresAt);
        }
    }

    // Constructed from server-side authentication and authorization sources.
    record AuthenticatedAdmin(
            String principalId,
            String accountableSubjectId,
            Set<ScopedPermission> permissions,
            Instant elevatedUntil) {
        AuthenticatedAdmin {
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(accountableSubjectId);
            permissions = Set.copyOf(permissions);
            Objects.requireNonNull(elevatedUntil);
        }
    }

    record ApprovalTarget(
            String tenantId,
            String requestId,
            String requesterSubjectId,
            long requestRevision,
            RequestState state) {
        ApprovalTarget {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(requesterSubjectId);
            Objects.requireNonNull(state);
            if (requestRevision <= 0) {
                throw new IllegalArgumentException("INVALID_REVISION");
            }
        }
    }

    static void requireBaseApprovalConditions(
            AuthenticatedAdmin actor,
            ApprovalTarget target,
            long expectedRequestRevision,
            Instant decisionTime) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(target);
        Objects.requireNonNull(decisionTime);

        boolean hasScopedPermission = actor.permissions().stream()
                .anyMatch(permission ->
                        permission.tenantId().equals(target.tenantId())
                        && permission.action().equals("refund.approve")
                        && decisionTime.isBefore(permission.expiresAt()));

        if (!hasScopedPermission) {
            throw new IllegalStateException("APPROVAL_NOT_AUTHORIZED");
        }
        if (!decisionTime.isBefore(actor.elevatedUntil())) {
            throw new IllegalStateException("FRESH_AUTHENTICATION_REQUIRED");
        }
        if (actor.accountableSubjectId()
                .equals(target.requesterSubjectId())) {
            throw new IllegalStateException("SELF_APPROVAL_FORBIDDEN");
        }
        if (target.state() != RequestState.REQUESTED) {
            throw new IllegalStateException("INVALID_SOURCE_STATE");
        }
        if (expectedRequestRevision != target.requestRevision()) {
            throw new IllegalStateException("REQUEST_CHANGED");
        }
    }
}
```

In the illustrative policy, at the exact moment of expiration the condition is no longer satisfied. `decisionTime` must be supplied by a trusted server within defined time boundaries, not taken arbitrarily from the client.

### 7.2. Guarantees the snippet does not yet provide

The snippet is part of a flow, not a complete policy:

- Branch or per-object scope and currency-based limits are not yet represented.
- Request contents must be loaded from an authoritative source; do not construct `ApprovalTarget` directly from the body.
- `accountableSubjectId` must come from a trusted identity link; the client must not select it.
- Permissions in the context are a snapshot. Revocation policy determines whether that snapshot can still be used or must be re-evaluated.
- Permission status and request state can change concurrently. Protection at the decision point is required.
- Refund calculations and limits still require corresponding domain and transaction logic.

The type name `AuthenticatedAdmin` does not create a security boundary by itself. Only trusted components may construct this context from verified evidence; binding it from the request breaks the example's assumptions.

### 7.3. Step-up authentication does not replace authorization

An operation may require fresh authentication or a time-limited elevated session. That helps confirm who is operating, yet does not prove:

```text
correct tenant
correct object
within limit
no self-approval
unchanged content
```

The conditions above must still be checked separately.

## 8. Executing administrative commands within consistency boundaries

### 8.1. Illustrative approval flow

```text
1. Authenticate principal and construct trusted context.

2. Begin transaction.

3. Load request by tenant and requestId.
   Lock or use version per chosen mechanism.

4. Evaluate permissions on the current request:
   scope, limits, validity, and administrative conditions.

5. Check:
   source state,
   requester differs from approver,
   expectedRevision matches current revision.

6. Write decision bound to approved content.
   Store required evidence and local audit/outbox.

7. Commit.
```

Do not read content, run all checks, and only then open a transaction just to assign `APPROVED`. Another person could modify the request between the two steps.

Locking the request record suffices only for data governed by that coordination protocol. If limits, permissions, or related info can change independently, consistency reasoning must extend to them as well.

### 8.2. Approval does not mean reservation or execution

The approve step may indicate acceptance by an authorized party. If financial limits are reserved only afterward, the execution step must still check reservation capacity per policy.

Do not use an approval decision to bypass `refundConfirmed + refundReserved <= refundableLimit`.

If the workflow requires reserving immediately upon approval, place reservation and decision inside the same appropriate consistency boundary. The two approaches carry different meanings and must be clearly described.

### 8.3. Idempotency for administrative operations

Administrators can also click twice or retry after losing a response. It is necessary to recognize the same command and return the result per contract without creating extra effects.

Idempotency keys must be bound to scope and command content. Same key with a different request or revision is not a valid replay.

If using a different key, the state machine and business uniqueness must still block duplicate approvals or executions outside policy. Administrative privileges do not remove the need for retry protection.

On revision conflict, do not silently replace expected revision with the new content so the command succeeds. A human decision does not automatically transfer to a different amount or object.

## 9. Acting on behalf of users must preserve the original identity

### 9.1. Separating the actor from the represented subject

A support agent may need to operate in a customer's context. In that case, storing only `userId = customer` loses the fact that the performer was staff.

Distinguish:

```text
initiatingPrincipal: initiating identity
effectiveSubject: business subject being represented
accountableSubject: subject accountable for the operation
delegation: scope and evidence of delegation or support session
executingService: executing service, if any
```

Example:

```text
initiatingPrincipal = support-agent-17
effectiveSubject = customer-42
accountableSubject = employee-17
delegation = support session for tenant T1, case C9
```

The order still belongs to the customer. Audit must show which staff member acted. Do not overwrite the original actor with the customer merely to make legacy APIs work.

### 9.2. Avoid merging permissions into a broader union

In act-as-user mode, restrict to actions permitted by the support session and corresponding business scope.

Taking the union of all staff permissions and all customer permissions can create a subject with capabilities neither party is permitted to use in that context.

A support policy may:

- Allow only viewing or a defined set of commands.
- Constrain tenant, object, and expiration.
- Require a support case or reason.
- Disallow using this mode for self-approval or altering authentication credentials outside dedicated workflows.
- Preserve the original actor across all related commands and events.

Case ID and support reason are context for checking and investigation, not automatic generators of access rights.

### 9.3. Role separation must use the right accountable identity

If staff A creates a refund on behalf of a customer and then switches to admin mode to approve, comparing `approverId` with `customerId` can let self-approval slip through.

Refund requests must record who actually created and is accountable, alongside the benefiting or related customer. Guards must apply role-separation policy on the appropriate identity.

Clients must not be allowed to modify `initiatingPrincipal`, `accountableSubject`, or the delegation chain to alter check outcomes.

## 10. Emergency privileges and exceptions must be modeled

### 10.1. Emergency privilege is a lifecycle-managed grant

An emergency mechanism, often called **break-glass**, may allow broader capabilities during an incident. It still needs to define:

| Component | Information needed |
| --- | --- |
| Subject | Who can activate and who is accountable? |
| Reason | Which incident or need permits usage? |
| Scope | Which tenants, resources, and actions are unlocked? |
| Duration | When does it start, expire, and get revoked? |
| Activation conditions | Is fresh authentication or workflow approval required? |
| Evidence | What is recorded for monitoring and post-action review? |
| Limits | Which conditions remain mandatory? |

An `emergency = true` flag in a request is not an emergency mechanism. The server must verify an authoritative special grant or session, within scope and still active.

Ending an emergency session must strip temporary capabilities per policy. An old token or stale permission copy should not keep privileges indefinitely.

### 10.2. Valid exceptions differ from invalid data

Business rules may permit refunding past the normal deadline if an authorized person approves an exception. There can then be a dedicated command and evidence for the deadline exception.

This does not mean permission to:

- Refund beyond the refundable amount in that model.
- Fabricate evidence of a successful transaction.
- Record an approver who did not actually make the decision.
- Delete history to make an exception look like the normal workflow.

If the business wants to disburse an additional goodwill amount beyond the original payment, model the exact business type rather than recording it as a refund that breaks refund invariants.

A good model states which rules allow exceptions, who decides, which data is affected, and which rules must still hold.

### 10.3. Emergencies do not eliminate failure boundaries

Broader privileges do not make an external service call atomic with the database.

If a refund command times out, administrators should not be allowed to mark it "not executed" just to try a new command. An unknown state, stable identifier, and appropriate verification flow are required.

Similarly, clicking "retry now" must still preserve idempotency and check effects that already occurred. Emergency privileges do not change the fact that communication results may not fully reflect business outcomes.

## 11. Configuration and data remediation are also business actions

### 11.1. Changing configuration can change the outcome of thousands of commands

Someone without direct approval rights can still cause major impact if allowed to edit:

```text
approval limits
auto-approval thresholds
list of authorized approvers
discount rules
integration tenant mappings
recipient accounts or identifiers
policy flags to skip a verification step
```

Therefore, analyze the whole chain:

```text
Edit policy
-> changes permitted command set
-> produces business effects
```

Granting permission to edit policy may require scope, review, or separating modifier and acceptor according to impact level. Do not check merely "has permission to edit configuration table."

### 11.2. Policy versions and effective timing

When policy changes, determine:

- Which policy applies to requests already created but unapproved?
- Are existing approvals still valid?
- Under which rules must queued commands be re-evaluated?
- Does revoking a permission affect unexecuted decisions?

The policy version can be stored in the decision for reconstruction. However, a stored old version does not automatically allow bypassing current revocation rules if policy requires re-evaluation.

Effective timing is part of the contract and should not depend randomly on whichever cache happened to be read.

### 11.3. Data remediation is not arbitrary column editing

During an incident, fixing an invalid state or rebuilding a projection may be needed. A remediation task should have:

```text
identified target object set
expected prior state
intended change
invariants to preserve
remediation run identifier
requester and executor
evidence or reason
post-application verification method
handling for re-runs and partial failures
```

A conditional update statement or business-level recovery command typically helps detect data that changed relative to plan.

If direct database updates are part of an allowed workflow, constraints, transactions, related data, and audit trails must all be accounted for. Editing a single status column alone can leave balances, outbox, or approval decisions inconsistent.

For ledgers or history-preserving data, linked reversing or adjusting entries may be needed rather than overwriting the original event. Discrepancies should not be erased to hide issues requiring reconciliation.

## 12. Service identities and audit must preserve the accountability chain

### 12.1. Workers should not use a shared administrator account

When an accepted command runs asynchronously:

```text
Requester
-> approver
-> application service
-> worker
-> external system
```

The worker needs its own service identity and least-privilege permissions for the execution step. Messages must link to the command, object, revision, and authoritative decision.

Do not send long-lived user tokens into queues just so workers can impersonate that user. Necessary delegation or context mechanisms must be designed with clear scope, expiration, and execution conditions.

If permissions must remain valid at execution time, the worker must re-check per policy. If acceptance creates a separate valid delegation, that delegation must be a controlled object, not a boolean in the message.

### 12.2. What must audit record?

According to decision-reconstruction needs and permitted data storage scope, one can log:

| Group | Useful data |
| --- | --- |
| Identity | Original principal, accountable subject, represented subject |
| Action | Command, decision type, object, and tenant |
| Content | Revision, references or snapshots needed for decision |
| Authority | Scope, grant, or support/emergency session used; policy version if needed |
| Reason | Reason code, case, or corresponding approval info |
| Outcome | Accepted, rejected, committed, or still undetermined |
| Linkage | Command ID, correlation ID, idempotency reference, and related events |
| Timing | Server timestamps needed to understand sequence |

Do not log tokens, passwords, secret keys, or full sensitive data simply because the operation was performed by an admin.

A reason in an input box is a claim by the operator, not proof that the operation was authorized.

### 12.3. Auditing successes and rejected attempts have different boundaries

For successful changes, local audit records or outbox entries can be saved in the same transaction so no committed result lacks evidence required by design.

For rejected attempts or rolled-back transactions, logs inside the rolled-back transaction will no longer exist. If retaining those attempts is required, a write path matching that boundary must be used.

Distinguish:

```text
attempted: an attempt occurred
accepted: command was accepted
committed: local changes committed
externalSucceeded: evidence of external effect succeeding exists
```

Do not log `SUCCEEDED` before commit or before evidence merely so every step shares one log label.

If durable evidence is a mandatory condition for accepting a high-risk action, the system must enforce that requirement when the audit path fails, rather than silently ignoring it.

### 12.4. People with mutation rights should not arbitrarily delete their own trails

Controlling read, write, and retention permissions on audit reduces the ability to delete or alter history to hide actions.

An account with permission to edit business data does not necessarily need permission to delete audit. Querying sensitive data in audit also requires a separate scope.

These mechanisms aid detection and investigation. They do not replace guards before committing a bad action.

## 13. Testing administrative subjects across action sequences

### 13.1. Matrix of scenarios to test

| Scenario | Guarantee to observe |
| --- | --- |
| Tenant A admin sends ID from tenant B | Cannot read or modify out-of-scope objects |
| Holds admin role but lacks `refund.approve` | Cannot approve solely because of role label |
| Has view permission but calls edit endpoint | View permission is not implicitly widened |
| Client sends `adminId`, `approvedBy`, or `isAdmin` | Server does not take them as identity or authority |
| Creator self-approves with same account | Blocked by role separation |
| Creator uses another account with same linked accountable identity | Role-separation policy still applies |
| Staff creates on behalf of customer then self-approves in another mode | Original accountable actor is not lost |
| Holder of `role.assign` self-grants permission outside delegable set | Cannot escalate permission or scope |
| Raise policy limit then use it to create out-of-authority effects | Policy-change paths are also controlled |
| Approve stale revision after amount or recipient changed | Old decision is not applied to new content |
| Two approvals or executions run concurrently | Does not create two decisions or two out-of-policy effects |
| Response lost then same command retried | Returns result per contract, no extra refund |
| Change idempotency key to re-run | State machine and business uniqueness still hold |
| Permission expired or revoked while command pending | Behavior follows defined validity policy |
| Elevated authentication session expired | Cannot exercise sensitive permissions based on expired context |
| Support session wrong tenant, wrong resource, or expired | Cannot expand scope via impersonation |
| Send `emergency=true` without valid grant | Does not activate emergency privileges from a request flag |
| Use break-glass to report success when external outcome unknown | Does not fabricate evidence or skip unknown-state management |
| Fail after partial writes before commit | Does not leave dangling decisions, holds, or outbox |
| Rollback of a rejected attempt | Attempt data needing retention still exists in designed audit path |
| Re-run remediation task | Does not double-apply or overwrite data outside intended set |

Role-separation tests must state clearly the identity scope the system actually knows. Do not claim to have prevented every case of "one person using multiple accounts" if only checking `accountId`.

### 13.2. Testing at different layers

**Policy and domain unit tests** verify scope, source state, revision, role separation, and time validity.

**Integration tests** verify constraints, transactions, locks, version control, idempotency, and audit/outbox write paths.

**API tests** verify that identity context comes from trusted sources, sensitive fields are not subject to mass assignment, and tenants are checked properly.

**Administrative flow tests** verify chains of granting permissions, changing policies, support actions, emergencies, and queue execution. A single correct endpoint does not prove the entire chain cannot be abused.

For concurrency, control execution scheduling with synchronization primitives and re-read committed data. Do not rely solely on response codes or hidden UI buttons.

### 13.3. What to re-read to draw conclusions?

Depending on the scenario, observe:

```text
request state and revision
who actually requested and approved
permission scope and validity
decision evidence
reserved and refunded amounts
count of external effects or dispatched instructions
idempotency records
audit, outbox, and executing service linkage
```

An API returning an error may have already committed before the response was lost. A log entry reading "admin approved" also fails to prove the right person, right content, or right tenant.

## 14. Actor profile for an administrative responsibility

When adding an administrative role or screen, describe the actor with a verifiable profile:

| Component | Questions to answer |
| --- | --- |
| Identity | Which principal is used and who holds actual accountability? |
| Responsibility | Which business work must the actor perform? |
| Capabilities | Which specific actions are permitted? |
| Scope | Which tenants, branches, objects, and limits? |
| Authority source | Who grants it, can it be re-delegated, and for what duration? |
| Additional conditions | Is fresh authentication, approval, or a support session needed? |
| Invariants | Which rules remain mandatory for this actor? |
| Role separation | Who may not create, approve, and execute the same request? |
| On-behalf context | How are original actor and effective subject preserved? |
| Concurrency and retries | Which mechanism protects decisions when data changes or requests repeat? |
| Exceptions | Which exceptions are valid, granted by whom, and which limits cannot be bypassed? |
| Evidence | What must be retained to reconstruct decisions and effects? |
| Revocation and recovery | How do permissions expire, and how are pending commands and bad data handled? |

A well-modeled administrator actor is a subject with clear capabilities and traceable accountability. When these boundaries exist in policy, domain, and transactions, new administrative paths maintain the same business guarantees the system provides to ordinary usage paths.
