# Role approval threshold

## 1. Which role actually holds sufficient authority?

In the **Approval Limits** chapter, a role approval threshold specifies which roles must approve a request, within what scope, and under what conditions before it can be executed.

For example, a small disbursement may require a supervisor; a large one requires a finance manager; a high-risk disbursement requires both a finance officer and an independent risk controller.

The question to answer is not merely "does this person have the `APPROVER` role?", but includes:

- Does that role have permission to approve the exact operation type?
- Does the permission apply to the specific tenant, business unit, and target object?
- Are the monetary authority, risk tier, and validity period sufficient?
- Does policy require one person or multiple people from distinct responsibility groups?
- Are the maker, beneficiary, or delegates excluded?
- Is the approval set still valid when the request is about to produce its business effect?

An endpoint that only uses `hasRole("APPROVER")` typically checks a very coarse condition. Without binding roles to objects, content, and transaction state, an abuser can still bypass the workflow.

## 2. Separating request policy from actor permissions

### 2.1. Two distinct decisions

**Request policy** determines what kind of evidence is required. It is derived from verified business data: operation type, amount, beneficiary, risk level, and policy version.

**Actor permissions** determine which parts of the policy that person is allowed to provide evidence for.

~~~text
Verified request data
    -> required approval policy

Identity + granted permissions + scope + current conditions
    -> responsibilities this person is allowed to fulfill

Valid evidence set
    -> whether state-transition conditions are satisfied
~~~

Do not choose the approval route based on a caller-declared role. A low-privilege user does not automatically downgrade a request to a lower route; an admin user does not automatically strip away independent control requirements.

### 2.2. Distinguishing four components

| Component | Meaning | Example |
|---|---|---|
| Role | Group of responsibilities and granted permissions | `FINANCE_MANAGER` |
| Scope | Objects or domains where the permission applies | Tenant A, branch B, supplier payment orders |
| Authority conditions | Constraints attached to the permission | Currency VND, max 100 million, currently active |
| Approval coordination requirement | How multiple pieces of evidence satisfy the policy | One finance person and one independent controller |

A role existing in a user's profile does not mean that role applies to every object. Someone can be `FINANCE_MANAGER` in tenant A and only a viewer in tenant B.

OWASP recommends denying by default and checking authorization on every request. Checks should use attributes and relationships tied to the target object rather than relying solely on a broad role label. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

## 3. Role matrices must express AND and OR accurately

### 3.1. Illustrative policy

Suppose value `A` is the total disbursement obligation in VND validly computed on the server. The thresholds below are hypothetical for the example:

| Value `A` | Role requirement |
|---|---|
| `0 < A <= 20.000.000` | One authorized user in `SUPERVISOR` **or** `FINANCE_MANAGER` **or** `FINANCE_DIRECTOR` |
| `20.000.000 < A <= 200.000.000` | One authorized user in `FINANCE_MANAGER` **or** `FINANCE_DIRECTOR` |
| `200.000.000 < A <= 2.000.000.000` | One `FINANCE_DIRECTOR` **and** one `RISK_CONTROLLER`, as two independent principals |
| `A > 2.000.000.000` | Separately designed exception workflow; do not execute automatically |

In rows involving financial responsibility, the person filling the role must have a monetary ceiling covering all of `A`, in the right currency and scope. A `FINANCE_MANAGER` with an 80 million ceiling cannot approve a 100 million order.

In the third row:

- `FINANCE_DIRECTOR` is responsible for approving the financial obligation.
- `RISK_CONTROLLER` confirms risk control within their assigned scope.
- Risk-control permission does not automatically grant monetary disbursement authority.
- One person holding both roles must not satisfy both slots alone.

Conditions for each responsibility must be defined. Do not force every role to share the same type of monetary ceiling if their duties differ; nor omit the ceiling for the financial authority holder.

### 3.2. Any two signatures do not equal two responsibilities

For a 300 million disbursement:

| Evidence | Sufficient under example policy? |
|---|---|
| Two `FINANCE_DIRECTOR`s, no `RISK_CONTROLLER` | Missing control responsibility |
| Two `RISK_CONTROLLER`s, no `FINANCE_DIRECTOR` | Missing financial responsibility |
| One person holding both roles approves alone | Does not satisfy two independent principals |
| One `FINANCE_DIRECTOR` and a different `RISK_CONTROLLER`, both valid | Satisfies the role portion |
| Both roles match, but belong to another tenant | Invalid |
| Two right-role users, but one piece of evidence is for an old content version | Insufficient for current version |

"Satisfies the role portion" still does not mean execution is permitted: state, budget, locked data, and other business invariants still apply.

### 3.3. No default path that weakens controls

If role configuration is missing, no eligible person exists, or the authorization service cannot provide data with the required trust level, do not transition the request to "no approval needed."

The request can enter a pending-assignment or configuration-error state. Exception routes must carry their own authority, not serve as a button to bypass all checks.

## 4. Avoid treating roles as a simple linear rank

### 4.1. Bugs from ordinal comparison

An error-prone implementation:

~~~java
if (actorRole.ordinal() >= requiredRole.ordinal()) {
    approve();
}
~~~

Enum declaration order does not prove authority relationships. An `ADMIN` managing accounts does not implicitly have authority to disburse funds; `FINANCE_DIRECTOR` cannot implicitly substitute for `RISK_CONTROLLER`.

Similarly, do not take a user's "highest-scoring" role and ignore remaining constraints.

In RBAC models, inheritance relationships and constraints must be explicitly defined. Role hierarchy does not mean every responsibility in an organization sits on a single linear ladder. [NIST RBAC FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs)

### 4.2. Role inheritance does not increase independent headcount

If policy lets `FINANCE_DIRECTOR` inherit `FINANCE_MANAGER` permissions, that person may qualify for a lower-tier financial slot in the right scope.

Yet they remain a single principal. Role inheritance does not create a second approver or synthesize a signature from another department.

Allowed relationships can be expressed via explicit permissions or role sets, for example:

~~~text
Financial slot for mid-tier route:
    FINANCE_MANAGER OR FINANCE_DIRECTOR

Risk control slot:
    RISK_CONTROLLER

Global constraint:
    slots requiring independence must be filled by distinct principals
~~~

If the organization supports another substitute role, the change must go through policy governance. Never infer substitution from titles like "senior", "head", or "admin".

## 5. Checking whether a permission grant qualifies

### 5.1. Grants must be scoped

An illustrative permission grant:

~~~json
{
  "grantId": "grant-example",
  "subjectId": "person-example",
  "role": "FINANCE_MANAGER",
  "tenantId": "tenant-a",
  "businessUnitId": "unit-b",
  "action": "PAYMENT_APPROVE",
  "currency": "VND",
  "maxAmount": "100000000",
  "validFrom": "2026-11-01T00:00:00Z",
  "validUntil": "2026-12-01T00:00:00Z",
  "status": "ACTIVE"
}
~~~

This is a server-side model for explaining policy, not data a client may submit to grant themselves permissions.

When evaluating a disbursement order, verify a valid grant path covering all relevant conditions:

~~~text
right subject
AND role or permission accepted by policy
AND right action
AND right tenant and object scope
AND right currency, sufficient ceiling if slot has monetary authority
AND active and not revoked
AND delegation conditions, if any, satisfied
~~~

Do not combine a role in tenant A with object view permission in tenant B to manufacture approval authority in tenant B. Conditions must belong to a valid grant path or an explicitly policy-permitted combination mechanism.

### 5.2. Identity and role sources

Actor identity must come from a verified authentication context. Never take `approverId`, `role`, `tenantId`, or `maxAmount` from the request body as authority grounds.

If using tokens carrying roles:

- Validate the token and issuer per system configuration.
- Check that the role's semantics and scope apply to the application.
- Define the permission-revocation latency accepted by policy.
- Do not treat an unexpired token as proof that permissions were never revoked.
- Do not trust internal identity-forwarding headers if external clients can set them.

Permission to view an approval screen and permission to execute an approval action may differ. Seeing a request in a list does not grant authority to approve that request.

### 5.3. Identifying the same principal

To enforce independence rules, the system needs a business-meaningful principal identifier, such as an employee ID or linked organizational identity.

If only username is used, one person with two accounts can be counted as two approvers. Do not use display email or display name as authoritative identifiers; they can change or be non-unique.

For service accounts, distinguish:

- The calling technical principal.
- The person or process it represents.
- The creator and accountable owner of the request.

A worker does not become an independent approver simply because it uses a different account from the order creator.

## 6. Separation of duties and delegation

### 6.1. No self-approval through another role

A person holding both create and approve permissions may be allowed to use those two functions on different requests. In the example policy, they cannot approve the very request they created.

Additional conflict-of-interest relationships may need exclusion: direct beneficiary, someone who modified significant data, or someone acting as delegate for the maker. This list must be defined by business rules, not guessed from role names.

Distinguish:

| Control type | Example |
|---|---|
| Grant-time control | Prevent the same person from holding two conflicting roles |
| Transaction-level control | May hold both roles but cannot approve requests they created |
| Approver-set control | Two mandatory responsibilities must be filled by two independent principals |

A system may use multiple types simultaneously. Blocking conflicting roles at grant time alone may be insufficient for temporary delegation or proxy accounts.

### 6.2. Delegation does not expand original authority

A delegation should specify:

- Grantor, grantee, and under which role.
- Covered action, tenant, business unit, and object types.
- Monetary ceiling or relevant business conditions.
- Validity window and revocation status.
- Whether sub-delegation is allowed.
- Relationship to the maker and other approvers.

Delegated permission must not exceed the scope and conditions the grantor is actually allowed to transfer. Do not let one person create two delegation paths to be counted as two independent responsibilities.

In the example policy, a delegate acting for the maker must not use delegation to bypass the no-self-approval constraint.

### 6.3. Configuration permissions also require control

If a user can self-grant `FINANCE_DIRECTOR` or edit policy so their current role can approve every order, checks at the approval endpoint can still be neutralized.

Role assignment, ceiling changes, inheritance edits, substitute-role changes, and exception creation require separate administrative scope, change history, and independent controls commensurate with risk.

Do not assume technical administrators hold financial decision authority. If an emergency mechanism exists, define the allowed operations, scope, duration, accountable owner, and review workflow.

## 7. Counting sufficient approvals by responsibility

### 7.1. The problem is assigning people to slots

For the high-value route in the example, there are two mandatory slots:

~~~text
Slot F: FINANCE_DIRECTOR with sufficient authority for the request.
Slot R: RISK_CONTROLLER with sufficient control scope.

Requires one person for F and a different person for R.
All evidence must belong to the exact request and content version.
~~~

Do not simply count rows in the approval table, roles in a token, or button clicks.

A case that must be handled properly:

~~~text
Person A qualifies for both F and R.
Person B qualifies only for F.

Valid assignment:
    B fills F.
    A fills R.
~~~

If the algorithm always greedily assigns A to F first and then concludes nobody can fill R, it will wrongly reject. With multiple slots, find a constraint-satisfying assignment rather than greedy assignment in list order.

### 7.2. Java example for two independent slots

The Java 17+ snippet evaluates only the evidence set for the high-value route. `EligibleApproval` objects must be constructed on the server after verifying the target object, snapshot, authority validity, and per-role conditions.

~~~java
import java.util.List;
import java.util.Objects;
import java.util.Set;

final class HighValueRolePolicy {
    enum Role {
        FINANCE_DIRECTOR,
        RISK_CONTROLLER
    }

    record EligibleApproval(
            String principalId,
            Set<Role> qualifiedRoles) {

        EligibleApproval {
            Objects.requireNonNull(principalId);
            if (principalId.isBlank()) {
                throw new IllegalArgumentException("Missing principal");
            }
            qualifiedRoles = Set.copyOf(qualifiedRoles);
        }

        boolean canFill(Role role) {
            return qualifiedRoles.contains(role);
        }
    }

    static boolean isSatisfied(
            String makerPrincipalId,
            List<EligibleApproval> approvals) {

        Objects.requireNonNull(makerPrincipalId);
        Objects.requireNonNull(approvals);

        for (var financial : approvals) {
            if (financial.principalId().equals(makerPrincipalId)
                    || !financial.canFill(Role.FINANCE_DIRECTOR)) {
                continue;
            }

            for (var controller : approvals) {
                if (controller.principalId().equals(makerPrincipalId)
                        || controller.principalId()
                            .equals(financial.principalId())) {
                    continue;
                }

                if (controller.canFill(Role.RISK_CONTROLLER)) {
                    return true;
                }
            }
        }
        return false;
    }
}
~~~

Limits of this example to keep clear:

1. `qualifiedRoles` is not client-submitted roles; it is the result of permission verification for that exact request.
2. `principalId` is a normalized principal identifier, not just a login session ID.
3. The code checks both slot assignment possibilities, handling the case where A has both roles and B has only the financial role.
4. One person having multiple records does not bypass the distinct-principal constraint.
5. The example only excludes the maker. If policy defines additional conflict relationships, exclude or evaluate them before accepting evidence.
6. The code does not perform locking, permission queries, budget checks, or payment dispatch.

Do not treat the return value of this function as a timeless permit. It reflects the checked input set at one point in the workflow.

## 8. Binding approvals to content and version

### 8.1. Evidence must specify what was approved

An approval record may need:

| Data group | Content |
|---|---|
| Object | Tenant, request ID, operation type |
| Version | Content version and approved snapshot |
| Approver | Principal, acting account, proxy relationship if any |
| Authority | Qualified roles, grant record, scope, and delegation source |
| Policy | Policy version, satisfiable slots, checked conditions |
| Decision | Approve or reject, timestamp, validity expiration, applicable reason |
| Traceability | Technical request ID and audit metadata |

If the system lets one piece of evidence apply to any of multiple slots the person qualifies for, still ensure one person does not fill multiple slots requiring independence. Storing the final slot assignment helps explain why the approval set qualified.

OWASP emphasizes ensuring users see critical transaction data, protecting confirmed data, and checking authorization before execution. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)

### 8.2. Significant changes must trigger re-evaluation

Changes such as increasing amount, changing currency, changing beneficiary, changing receiving account, changing funding source, or changing obligation group can invalidate the initial role route.

In the illustrative policy, they create a new content version and prevent old evidence from satisfying the new version. The client must see and confirm the exact new content.

Distinguish two version types:

- **Content version:** changes when business data requiring approval changes.
- **Technical update version:** used for concurrency control; may change when recording an additional decision.

Do not invalidate the first signature merely because a second signature is recorded, if business content has not changed. Conversely, never preserve the content version when the beneficiary or amount changed.

### 8.3. Reference state machine

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingApproval: lock content and policy
    PendingApproval --> PendingApproval: add partial evidence
    PendingApproval --> Ready: required slots and valid principals satisfied
    PendingApproval --> Rejected: rejected per rules
    PendingApproval --> Draft: edit significant content
    Ready --> PendingApproval: evidence no longer satisfies
    Ready --> Draft: edit significant content
    Ready --> ExecutionQueued: final check and record order
    ExecutionQueued --> Executed: confirm result
    ExecutionQueued --> ReconciliationRequired: external outcome unclear
~~~

Cancellation and expiration branches may be added per business needs. Do not allow clients to set `Ready` directly or bypass `PendingApproval`.

A request with a rejection decision must not automatically become ready simply because another approval arrives late. Policy must define whether rejection terminates the approval cycle and enforce all decisions through the same state machine.

## 9. Transactions and concurrent permission changes

### 9.1. Recording decisions within a consistent boundary

Reference flow:

~~~text
BEGIN
  1. Extract identity from authenticated context.
  2. Read and lock or version-check the request to be approved.
  3. Check tenant, object-level permission, and state.
  4. Compare the content version viewed by the user.
  5. Read policy and check permission validity, scope, and delegation.
  6. Check conflicts of interest.
  7. Record evidence bound to the exact principal and content.
  8. Re-read valid evidence set and check whether all slots are satisfied.
  9. Transition state if conditions hold; record audit and idempotency.
COMMIT
~~~

An equivalent unique constraint can be used:

~~~text
UNIQUE(tenantId, requestId, contentVersion, approverPrincipalId)
~~~

In the example model, one principal contributes one approval decision per content version. If withdrawing or changing decisions is supported, use a dedicated history model and validity rules; never delete audit rows and insert new ones to inflate headcount.

### 9.2. Locking the request does not automatically lock all permissions

In PostgreSQL, row locking coordinates competing operations on that row. To protect a decision, identify all data participating in the invariant and use an appropriate access order. [PostgreSQL Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)

For instance, two transactions might approve concurrently while a third edits content or rejects. If all follow the request's lock/version protocol, relevant state transitions are serialized.

Yet locking the request row does not stop an administrator from revoking a role in an external identity service. Nor does it make a permission cache up to date.

### 9.3. Explicitly define the impact of permission revocation

One option in this lesson is: **at the execution-order creation gate, evidence counts only if the underlying permissions remain valid under revocation policy**.

To enforce that option, the system needs a suitable mechanism, such as:

- Permission data in the same consistency domain with a protocol coordinating against revocation operations.
- Permission versions or revocation markers checkable by the decision gate.
- A centralized authorization service with defined guarantees and latency bounds.
- A pending state when required validity cannot be verified.

Storing `authorizationRevision` in the approval row alone does not prove that revision is still current. It is useful for reconciliation when paired with a corresponding verification mechanism.

If the system accepts a revocation delay window, treat it as an intentional policy choice and risk control. Never describe an asynchronously cached system as if permissions were revoked instantaneously everywhere.

## 10. Final execution gate and business invariants

### 10.1. Do not execute solely because an approved flag is set

Before creating an execution order, verify:

1. Current content matches the approved version.
2. Locked policy is still permitted to be applied.
3. Evidence set is still valid and can be assigned to satisfy all independent slots.
4. No rejection, cancellation, hold, or revocation blocks execution.
5. Cumulative limits, budget, and business conditions still hold.
6. No other execution order exists for the same intent.

Refund example:

~~~text
right permission on original transaction
AND sufficient role-based evidence
AND valid state transition
AND already refunded + currently reserved <= total eligible refundable amount
AND at most one side effect for the same intent
~~~

A `FINANCE_DIRECTOR` approval does not make an over-limit refund request valid. Roles do not allow bypassing invariants unless policy defines an explicit exception operation; many core invariants permit no such exceptions.

### 10.2. Commitment boundaries must be clear

One approach is writing the state transition, immutable execution order, and outbox record in the same transaction. Workers use the locked order rather than fetching amount or beneficiary from a mutable record.

Define how to handle permission revocation after an order is committed but before external dispatch:

- If the order is already considered validly committed, handle cancellation per defined workflow.
- If permissions must still be valid at dispatch time, workers check according to that policy.
- If the external side effect already occurred, handle the result or compensate per business rules; never simply clear the approved flag.

An internal transaction does not span external payment services. Never promise instant cancellation of an order already accepted by a partner if no mechanism exists to perform it.

### 10.3. Retries do not create extra approvers or payout orders

Layered protection:

| Layer | Control |
|---|---|
| Retrying same approval intent | Properly scoped idempotency key and payload check |
| One principal with multiple accounts | Normalized principal ID and contribution constraint |
| Concurrent decision submissions | Locks/versioning, unique constraint, and state machine |
| Retrying execution-order creation | Unique business identifier or conditional state update |
| Worker receiving duplicate events | Idempotent handling and partner idempotency if supported |
| Timeout with unknown outcome | Query, wait for confirmation, or reconcile |

When returning a stored idempotency result, still check read permission. Same key with a different payload must return a conflict per contract.

An outbox alone does not make external side effects happen once. Never switch keys and create a new order solely because no response was received.

## 11. APIs and UIs must reflect conditional authority

### 11.1. Clients submit decisions, not authority

Illustrative request:

~~~json
{
  "requestId": "payment-request-example",
  "expectedContentVersion": 4,
  "decision": "APPROVE",
  "comment": "Supporting documents verified."
}
~~~

The server obtains the approver from the authenticated session, reads permissions, and computes which slots the evidence can fulfill.

Do not trust fields such as:

~~~json
{
  "approverId": "another-person",
  "role": "FINANCE_DIRECTOR",
  "approvalCount": 2,
  "skipRiskController": true,
  "status": "Ready"
}
~~~

These are examples of data not allowed to decide authority, not a recommended input contract.

### 11.2. UI buttons are not security boundaries

The UI can use `canApprove` to display a button and explain what the user needs to do. That value is only a UX-supporting snapshot.

The server must re-check when the action is invoked. If the role changed or the content version no longer matches, a still-visible button does not make the action valid.

Response codes can distinguish:

| Situation | Illustrative handling |
|---|---|
| No permission to act on object | Authorization error per contract; may hide object existence |
| Content or state changed | Conflict error, such as 409 |
| Valid submission but approval set still incomplete | Keep pending state; return progress user is allowed to see |
| Required permission source cannot be verified | Availability error or explicit pending state |

Do not treat "I was able to approve my part" as "the entire request is ready." Responses should distinguish the newly recorded decision from overall status.

### 11.3. Do not expose unnecessary permission charts

Users allowed to view a workflow may need to know which control responsibility is still missing. They are not implicitly permitted to view every role, monetary ceiling, and delegation relationship across the organization.

Helpful error messages should be actionable without leaking other tenants' data or sensitive internal rationale. Detailed logs belong in access-controlled channels.

## 12. Testing abuse scenarios and policy correctness

The table below describes scenarios to verify for an implementation, not test results from a specific system.

| Scenario | What to verify |
|---|---|
| Right role, wrong tenant | Cannot approve out-of-scope objects |
| Right role, wrong branch or action | Does not combine permissions from different scopes |
| `FINANCE_MANAGER` lacks monetary ceiling | Cannot provide financial evidence for that order |
| Technical `ADMIN` lacks financial permission | Cannot approve merely because role name sounds high |
| Two people are both `FINANCE_DIRECTOR` | Cannot substitute for `RISK_CONTROLLER` slot |
| One person holds both roles | Does not satisfy two independent principals |
| One person uses two accounts | Not counted as two people |
| Maker switches to another role | Cannot self-approve their own request |
| Maker's proxy or delegate | Cannot bypass defined conflict rules |
| Expired, revoked, or out-of-scope delegation | Not counted as valid permission |
| A has two roles, B has only `FINANCE_DIRECTOR` | Accepts assignment B=financial, A=control if other conditions hold |
| Reordering evidence list | Does not change sufficient/insufficient outcome of the same set |
| Resubmitting same approval or idempotency key | Does not increase fulfilled people or slots |
| Client sends role or `approvalCount` | Does not affect authority data |
| Editing beneficiary or amount after approval | Old evidence does not apply to new content |
| Concurrent approve, edit content, and reject | No ready state produced contrary to rules |
| Role revoked prior to execution gate | Applies defined validity policy and committed latency bounds |
| Permission source down or cache stale | Does not silently accept low-trust data |
| Changing role config or inheritance | Does not retroactively weaken controls outside change governance |
| Batch, import, worker, or admin API | No execution path bypasses common policy |
| Worker redelivery or timeout | No extra side effects for the same intent |

Tests must cover both rejected and valid cases. Testing only rejection of wrong roles can miss false rejections caused by flawed slot-assignment algorithms.

Useful properties:

- Adding a duplicate of the same evidence does not create another independent person.
- Reordering the evidence set does not change the result.
- Removing valid evidence never turns an insufficient set into a sufficient one.
- A role removed from the eligible set does not silently gain substitute authority.
- Evidence from a different content version does not satisfy the current version.

For concurrency, inspect committed data, the selected evidence set, final state, and side-effect count. An error HTTP response does not prove the transaction was not committed.

## 13. Audit and change governance

Audits must record enough to answer who approved which content, under which role and permissions, under which policy, and how the evidence set opened the execution gate.

Monitor these events specifically:

- Granting, revoking, and scoping roles.
- Creating, modifying, and revoking delegations.
- Editing threshold policies and substitute roles.
- Approving, rejecting, expiring, and invalidating approval sets.
- Creating execution orders, cancelling, and confirming outcomes.

Policies require versioning and effective timestamps. When changing them, define impact on new requests, pending requests, and approved-but-unexecuted requests. Never let one node use the old route while another switches to the new route without transition rules.

Do not delete history when a role is revoked. An approval may have been valid when recorded yet no longer eligible at the current execution gate; both facts are needed to explain the decision.

Logs and support tools also need access control. Never write secret tokens or full sensitive account data into general logs.

## 14. Invariants to preserve

A role approval threshold is effective when:

- Policy derives from the target object and verified business data.
- Roles apply together with action, scope, monetary/risk authority, and duration.
- One person with multiple roles remains one principal for independence checks.
- The approval set fulfills each required responsibility, not merely a row count.
- Evidence binds to exact content and version.
- Content edits, permission changes, or revocations are handled under explicit policy.
- No execution channel bypasses final checks, transactions, and deduplication.

Role names organize permissions. Safe decisions require proving the right people are assuming the right responsibilities on the right transaction, and that evidence remains valid at the chosen execution boundary.
