# Delegated authority — Authority granted through delegation

## 1. Delegation is a conditional relationship

In the **Delegation** chapter, delegated authority is authority that allows a principal to perform a set of actions on behalf of another principal, within defined scopes and conditions. The delegate still retains their own identity; the system must know both the principal directly performing the action and the principal who granted the authority.

For example, a department head delegates to a colleague the authority to approve certain expense requests while on leave. That colleague does not automatically become the department head, is not permitted to approve every expense, and is not permitted to use all functions of the department head's account.

In business logic security, risk arises when an application reduces delegation to an `isDelegate` flag, a role name, or a client-supplied `onBehalfOf` field. Even a genuine delegation grant can still be used on the wrong object, for the wrong action, beyond limits, after revocation, or to bypass an approval workflow.

A proper design must simultaneously answer:

- Who has the right to grant this authority, and to what extent?
- Who is eligible to receive it, in which tenant, and under what status/eligibility conditions?
- Which actions may be performed on which objects?
- Within what time window, state, and limits is the authority valid?
- Does its use still comply with the state machine, separation of duties, and duplicate-request checks?
- When the underlying source authority changes or is revoked, how are in-flight or pending operations handled?

This lesson builds a concrete business model to answer those questions. It does not assume that every organization shares the same delegation policy.

### Distinguishing from impersonation

RFC 8693 distinguishes delegation, in which the acting party retains its own identity and acts on behalf of another party, from impersonation, in which the acting party is treated as the represented principal within a certain scope of rights. [RFC 8693, Section 1.1](https://www.rfc-editor.org/rfc/rfc8693#section-1.1).

In this lesson's model, the actor's identity is not replaced by the grantor's identity. Nor are passwords or personal tokens shared to perform delegation. The application stores the delegation relationship and verifies that relationship when making business decisions.

## 2. Running example and participating principals

An expense request management platform has the following rules:

- Lan is the head of the Operations department in tenant A, with authority to approve expenses up to 20 million VND within the department.
- Lan is permitted to delegate part of her approval authority to an eligible person within the same tenant.
- Lan grants Minh authority to approve up to 5 million VND per request, with a total delegated usage budget of 10 million VND during the grant's validity period.
- Minh may only approve requests belonging to Operations, and may not modify the amount, beneficiary, or state outside the approval step.
- Policy prohibits both the direct approver and the principal providing the authority from self-approving a request they created themselves.
- Minh is not permitted to further delegate this authority to anyone else.

The two limits have different meanings: 5 million is the per-approval cap; 10 million is the total committed cap through the grant. A rejected approval does not consume the budget. An approved action may only restore budget if there is a separate refund/reversal rule—it is never automatically restored merely because the client resends a request or deletes history.

| Role in the relationship | Example | Points to note |
|---|---|---|
| Grantor | Lan | Must have permission to create the grant and possess authority allowed to be delegated |
| Grantee | Minh | The specific principal authorized by the grant to act, not just anyone who knows the grant ID |
| Actor | Minh when calling the approval API | Derived from the verified authentication context |
| Authority owner (principal of the source authority) | Lan in this example | Must be distinguished from the actor to enforce limits and conflict-of-interest checks |
| Resource or business object | A specific expense request | Has its own tenant, department, amount, version, and state |
| Beneficiary | Recipient of the disbursement | Does not automatically match the actor, grantor, or request creator |
| Technical executor | Approval service or payout worker | Has its own service identity; must not autonomously expand business authority |

In some models, source authority belongs to an organization or a title/position rather than an individual. In that case, the authority-owning principal and succession rules must be redefined. The entire model should not be inferred merely from the signer's display name.

## 3. Computing effective authority from multiple conditions

A grant that was valid at creation time is not sufficient for every subsequent use to be valid. Each decision must check the grant against the actor, the target object, and current policy.

In this lesson's **authority dependent on current source authority** model, this can be expressed as:

```text
allow(actor, action, object, grant, now) =
    actor is authenticated
    AND actor is indeed the grantee of the grant
    AND actor remains eligible to hold and use that delegation type
    AND grant is active, matches the expected version, and has not been revoked
    AND action belongs to the delegated action set
    AND object belongs to the delegated object scope and tenant
    AND grantor still holds source authority permitted to be delegated for action/object
    AND time and all limits are satisfied
    AND state machine permits the state transition
    AND guards such as approvals and separation of duties are satisfied
```

Do not take the union of the grantor's permissions and the grantee's permissions to allow whatever either person can do. A grant must narrow the authority being used for a specific operation.

Conversely, it is not mandatory for the grantee to already possess the same direct approval authority as the grantor, unless policy requires it. Minh might not have independent approval authority yet still be eligible to receive a bounded grant. "Eligible to use delegation" and "already holds the same direct permission" are two different conditions.

### Current authority vs. snapshot at issuance time

This lesson chooses the rule: if Lan loses her Operations approval authority, Lan's grant must not produce new approvals based on her old authority. The grant's `ACTIVE` status does not automatically bypass this check.

A system may have a different model, such as independent authority granted by the organization that does not automatically terminate when the grant creator changes roles. In that case, that authority must be modeled as a distinct authority type, clearly specifying who can grant and revoke it. Do not allow an old snapshot to accidentally turn into perpetual authority.

An increase in source authority does not automatically expand an existing grant either. If Lan's cap is raised to 50 million, Minh's 5-million grant remains 5 million until a valid modification decision is made.

### Evaluating limits for a decision

For expenses using the same currency and the same amount-calculation rules, the approvable amount must satisfy all applicable caps:

```text
request_amount <= grant_per_action_limit
request_amount <= grant_remaining_budget
request_amount <= current_delegable_limit_of_grantor
request_amount <= other_applicable_business_limits
```

Suppose the grant has used 6 million out of 10 million total. A new request worth 4.5 million is below the 5-million per-action cap, but must still be rejected because only 4 million of the grant budget remains.

Do not convert currencies using a simple numeric comparison. If multiple currencies are supported, a conversion policy, exchange-rate timestamp, rounding rule, and budget accounting currency are required. The examples in this lesson use only VND with integers in the defined storage unit.

## 4. Grant model: enough data to enforce, not just to display

A business grant may include:

| Data group | Illustrative fields | Role |
|---|---|---|
| Identity | `grant_id`, `tenant_id`, `version` | Identifies the record and the version of the granted policy |
| Principal relationship | `grantor_id`, `grantee_id`, `authority_ref` | Binds the grantor, grantee, and source authority |
| Actions | `allowed_actions` | Specific business action names, such as `expense.approve` |
| Scope | `resource_type`, `department_id`, set of object IDs if needed | Limits applicable objects |
| Time | `valid_from`, `valid_until` | Validity interval checked against an authoritative clock |
| Limits | `currency`, `per_action_limit`, `total_budget`, `used_budget` | Controls per-operation and cumulative amounts |
| Workflow | `status`, `approval_ref`, `policy_version` | Links the grant to activation conditions and policy |
| Redelegation | `allow_redelegation`, `parent_grant_id` if supported | Controls onward delegation and provenance |
| Revocation | `revoked_at`, `revoked_by`, `revocation_reason` | Determines termination of authority and traceability |

Example business representation, not a standard token format:

```json
{
  "grant_id": "grant-042",
  "tenant_id": "tenant-a",
  "version": 3,
  "grantor_id": "lan",
  "grantee_id": "minh",
  "authority_ref": "ops-approval-authority",
  "allowed_actions": ["expense.approve"],
  "resource_scope": {
    "resource_type": "expense_request",
    "department_id": "operations"
  },
  "valid_from": "2026-11-22T01:00:00Z",
  "valid_until": "2026-11-29T01:00:00Z",
  "currency": "VND",
  "per_action_limit": 5000000,
  "total_budget": 10000000,
  "used_budget": 0,
  "allow_redelegation": false,
  "status": "ACTIVE",
  "policy_version": "expense-delegation-7"
}
```

A grant ID is an identifier for selecting a delegation relationship, not proof that the caller owns that authority. The server must still match the grantee against the actor from the authenticated context.

### Which data comes from where?

The client may send `delegationId`, the request to be approved, and the request version it is viewing. The server must read the tenant, department, amount, creator, beneficiary, and current state from authoritative sources.

Do not use a smaller `amount` sent by the client for limit checks and then approve a request with a larger amount in the database. Do not take `grantorId` from the request body to replace the grantor stored on the grant.

Null or empty values also need clear semantics. A missing `department_id` must not be interpreted as all departments unless policy allows it. `per_action_limit = null` must not accidentally become unlimited due to a default branch.

### Dynamic scope must be re-evaluated

If a grant applies to "requests belonging to Operations", a request moved to another department may no longer be in scope. If scope relies on ownership or project membership relationships, those relationships can also change.

It must be determined whether scope is a fixed set of objects at grant time or a dynamic condition evaluated at use time. With dynamic conditions, evaluate against current data protected with sufficient consistency for the decision; do not rely solely on a list previously loaded in the UI.

## 5. Grant lifecycle and business invariants

An illustrative state machine for a grant that requires approval before use:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Propose delegation
    DRAFT --> PENDING_APPROVAL: Submit for approval
    PENDING_APPROVAL --> ACTIVE: Approve and satisfy activation conditions
    PENDING_APPROVAL --> REJECTED: Reject
    ACTIVE --> SUSPENDED: Suspend per policy
    SUSPENDED --> ACTIVE: Re-evaluate and resume
    ACTIVE --> REVOKED: Revoke
    SUSPENDED --> REVOKED: Revoke
    ACTIVE --> EXPIRED: Expire
    SUSPENDED --> EXPIRED: Expire
    REJECTED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
```

Not every type of grant requires a second approver. If policy permits direct issuance, the activation path must still fully verify issuance authority and limits. The diagram does not impose a universal approval requirement for every organization.

`ACTIVE` is a necessary condition in this model, not sufficient for use: before `valid_from` it cannot yet be used; at or after `valid_until` it has already expired, even if a job updating status to `EXPIRED` has not yet run.

| Invariant | Failure to prevent |
|---|---|
| Grantor has permission to create the right grant type and does not grant beyond allowed authority | Self-granting higher privilege or abusing technical admin permissions |
| User is the exact grantee and holds eligible current status | Sharing a grant ID or using a suspended account |
| Grant scope is no broader than what is allowed to be delegated | Switching tenant, department, action, or object |
| Cumulative usage never exceeds budget, and one operation debits only once | Bypassing limits via race conditions or retries |
| Unactivated, revoked, or expired grants produce no new effects | Bypassing approval or using stale authority |
| Material changes to the object invalidate prior approval per policy | Approving a small amount then modifying price or beneficiary |
| Actor and source authority are always traceable | Logging all actions as if the grantor performed them directly |
| Delegation does not bypass workflow guards | Self-approval, invalid state use, or skipping approval tiers |

Increasing limits, adding actions, or changing the grantee must be controlled, versioned changes that require re-approval if policy demands. Do not edit the contents of an approved grant while keeping the approval evidence issued for the old scope.

Revocation does not erase usage history. In this model, a `REVOKED` grant must not automatically return to `ACTIVE`; if re-delegation is needed, create a new grant or run a new issuance workflow with a clear audit trail.

## 6. Object-level authorization, separation of duties, and confused deputy

### Permission on the grant and permission on the object are two separate checks

Minh may read and use his own grant, yet is not automatically allowed to approve every request. Each operation must simultaneously check the grant's scope and the current attributes of the expense request.

Examples:

| Scenario | Outcome in this lesson's model |
|---|---|
| Operations request, 4 million, within window and sufficient budget | May be permitted if all other guards pass |
| Operations request, 8 million | Rejected for exceeding per-action cap |
| Sales request, 2 million | Rejected as outside delegated department |
| Tenant B request, 2 million | Rejected as outside tenant |
| Request created by Minh | Rejected under actor no-self-approval rule |
| Request created by Lan | Rejected under authority-owner no-self-approval rule |
| Cancelled or already approved request | Cannot perform a new approval state transition |

The rule regarding requests created by Lan is a specific policy of this example, not a universal definition of delegation. The takeaway is that conflict-of-interest checks must examine the exact principals that policy cares about, rather than merely swapping `approverId` for another person and treating it as independent.

### Do not use delegation to count one authority source as two approvers

If a workflow requires two tiers or two independent approval sources, having Lan approve once and then Minh approve a second time using Lan's own authority may fail the independence requirement. Authority provenance must be stored and independence rules enforced at each step.

Two different accounts are not guaranteed to represent two independent people if the system allows one person to control both. Identity-linking rigor must match the application's risk model.

### Confused deputy: a service using broad privilege for a weak request

A service whose technical account is allowed to update many requests can become a privilege-escalation tool if it merely sees an `On-Behalf-Of: lan` header and uses its own privilege to approve.

The service must determine the actor from a verified context, look up the right grant, match the grantee, and verify all business conditions. A service's technical permission to write to the database is not the caller's business authority.

If there is a customer-support or admin feature to act on behalf of users, model it as a distinct action with its own scope and audit. Do not lump it into ordinary delegation and allow it to bypass grant limits by default.

## 7. Binding decision, limits, and effects in the same transaction

Checking a grant with an `if` statement before updating a request does not provide atomicity. While a request waits, the grant may be revoked, the request modified, or another request may consume the remaining budget.

### Race condition on cumulative budget

Suppose a grant has 6 million remaining. Two concurrent requests attempt to approve two requests of 4 million each:

```text
Request A: reads remaining budget = 6 million -> passes.
Request B: reads remaining budget = 6 million -> passes.
Request A: approves 4 million.
Request B: approves 4 million.
```

Each individual check passes, yet total usage of 8 million exceeds the budget. The check and the debit must be protected together by locks or conditional updates within an appropriate transaction.

### Illustrative transaction boundary

With the grant, request, budget, and source authority in the same database, a decision may consist of:

1. Authenticate the actor and determine the authoritative tenant.
2. Identify the operation using an idempotency key and a request-content fingerprint.
3. Acquire processing rights on related records in a consistent lock order.
4. Check the actor, current source authority, grant, object, approvals, and time against current data.
5. Verify the authoritative amount, debit the budget, and transition state exactly once.
6. Record approval provenance, idempotency result, audit, and outbox if applicable.
7. Commit all or roll back all on failure.

If current authority data lives in an external system, a local transaction cannot lock that data by itself. A freshness policy, authority version, revocation epoch, or corresponding consistency check mechanism is required. An authority check call before the transaction does not prove authority will not change during the remaining window.

### Java service skeleton

The code below is an outline using business interfaces, not a standalone runnable program:

```java
@Transactional
public ApprovalResult approveWithDelegation(
        Actor actor, UUID grantId, UUID requestId,
        long expectedRequestVersion, String idempotencyKey) {

    Operation operation = operations.claimOrLoad(
        actor.tenantId(), actor.id(), "expense.approve", idempotencyKey,
        fingerprint(grantId, requestId, expectedRequestVersion)
    );

    if (operation.isCompleted()) {
        access.requireCanReadApprovalResult(actor, operation);
        return operation.savedResult();
    }

    // Lock the grant, budget, request, and related authority source
    // in an order consistent with all modification or revocation flows.
    LockedApprovalContext ctx = repository.lockApprovalContext(
        actor.tenantId(), grantId, requestId
    );
    Instant decisionAt = trustedClock.instant();

    policy.requireActorIsEligibleGrantee(actor, ctx.grant());
    policy.requireActiveGrant(ctx.grant(), decisionAt);
    policy.requireCurrentDelegableAuthority(ctx.authority(), ctx);
    policy.requireActionAndObjectInScope("expense.approve", ctx);
    policy.requireIndependentApprover(actor, ctx);
    policy.requireValidWorkflowAndVersion(ctx, expectedRequestVersion);

    Money amount = ctx.expenseRequest().authoritativeAmount();
    policy.requireWithinAllLimits(ctx, amount);

    budgets.consumeOrThrow(ctx.grant(), amount);
    approvals.approveOrThrow(
        ctx.expenseRequest(), actor.id(), ctx.grant(), decisionAt
    );

    ApprovalResult result = ApprovalResult.from(ctx, actor, decisionAt);
    audit.recordDelegatedApproval(ctx, actor, amount, decisionAt);
    outbox.recordApproval(ctx, result);
    operations.complete(operation, result);
    return result;
}
```

`claimOrLoad` must handle duplicate keys, in-progress keys, and the same key with a different fingerprint. The operation record, request state, budget, audit, and outbox in the example must participate in the same transaction. Write steps must detect wrong affected-row counts or conflicts and trigger appropriate rollback; do not merely call a repository and ignore the return result.

`lockApprovalContext` is a design requirement to implement, not a method name that guarantees consistency by itself. All flows that modify amounts, change departments, alter permissions, or revoke related grants must participate in the same locking/versioning mechanism. When multiple records are involved, define a deterministic lock order and conflict retry strategy to avoid partial writes or unhandled deadlocks.

The completed-operation branch produces no new effects. It checks current read permission on the result rather than implicitly allowing reads merely because the caller knows the key. A grant revoked after a successful approval does not trigger a new approval when the client retries; policy may or may not allow that user to re-read historical results.

### Supporting data constraints

The following mechanisms can reinforce invariants, depending on the schema:

```text
UNIQUE (tenant_id, actor_id, action, idempotency_key)
UNIQUE (tenant_id, request_id, approval_step)
CHECK (used_budget >= 0 AND used_budget <= total_budget)
```

The approval-step constraint assumes each step has only one authoritative approval; if the workflow allows re-approval, an approval round or corresponding version identifier is needed. With multiple currencies, additionally verify matching currency and storage units.

A budget update can include the condition `used_budget <= total_budget - amount` and check affected row count. However, that update must still be tied to the request state transition in the same transaction; otherwise, a debit could occur without approval or approval without debit.

### Approval must bind to the approved content

Store the request version, amount, currency, beneficiary, and policy-relevant facts at approval time. If the amount or beneficiary changes afterward, the payout step must not reuse the old approval as if the content had not changed.

The request can be transitioned back to needing re-approval or an approval matching an outdated version rejected. Do not simply check an `approved = true` flag regardless of change history.

## 8. Revocation and authority changes during processing

Revocation requires observable semantics. In a model using locks in the same database, the revocation flow and grant-usage flow must be serialized at a clear decision point.

| Winning order at synchronization point | Outcome |
|---|---|
| Revocation commits before the operation acquires grant-usage rights | New operation is rejected |
| Valid grant-usage operation completes its transaction first | Committed result is preserved in history; revocation blocks subsequent uses |
| New operation is waiting for the lock when the grant is revoked | After acquiring the lock, it must read and verify current state, not use a pre-read copy |

The moment an administrator clicks a button does not instantaneously take effect across all services. If the UI reports "revoked", it must be clear which operations were serialized before that point, which are waiting, and what boundary the system commits to.

### Caches and non-expired tokens

A revoked grant may still appear in a cache or an unexpired token. If the requirement is to block new usage immediately after the authoritative revocation point, the decision source must not rely solely on a copy still within its TTL without a corresponding guarantee mechanism.

Current lookups, authority epochs/versions, revocation checks, or other appropriate synchronization designs may be used. If bounded revocation delay is acceptable, that delay must be specified and controlled as part of policy. Short token lifetimes bound certain windows but do not by themselves provide immediate revocation.

### When workers and external effects are involved

Approving a request and transferring money are two distinct business boundaries. One of the following rules, or an equivalent model, must be chosen explicitly:

- A committed approval is a valid commitment; revoking the grant does not automatically erase that commitment. The payout step uses the still-valid approval along with dedicated payout guards.
- The workflow requires delegated authority to remain valid up to the payout step; the worker must re-verify before executing a new external effect.

Do not assume a single rule fits every system. Revoking authority does not automatically reverse already-transferred money; cancellation or compensation requires its own workflow.

If a worker checks the grant and then calls an external system, a gap still exists between check and execution. Guaranteeing revocation blocking at the execution boundary requires a mechanism supported by the executing party, or a coordination design and clear commitment acceptance point. A `grant_version` field in a message has no enforcement effect if the executing party does not check it.

An outbox helps deliver committed decisions without losing notifications when a process crashes; it does not by itself make external calls execute only once. Use a stable operation ID and deduplication at the side-effect destination.

## 9. Redelegation and limits on delegation chains

The running example disallows onward delegation. If a system supports Lan -> Minh -> Hoa, each step must be explicitly permitted; do not infer that authority to use is also authority to pass to someone else.

A child grant must not expand beyond the authority that the parent grant permits to be redelegated. Depending on policy, ensure:

- The child grant's actions are a subset of what is permitted to be redelegated.
- Object scope and tenant do not expand.
- Validity window does not exceed the parent grant's dependent window.
- Per-action cap does not exceed the redelegable cap.
- Total budget is allocated or debited across the chain through a mechanism that does not multiply entitlement.
- Chain depth is bounded and invalid cycles are prevented.
- When source authority or a parent grant is revoked, child grants have clearly defined dependent behavior.

For example, Minh has 4 million in remaining budget and must not create two child grants of 4 million each and let both spend independently to 8 million. Budget can be reserved up front per child grant or debited against the parent budget as children consume it; each option requires appropriate invariants and transactions.

Checking for absence of cycles alone is insufficient. A linear chain can still widen scope, multiply budgets, or obscure the source authority.

In the current-authority-dependent model, using a child grant requires verifying dependent relationships at the authoritative business source. Do not trust a parent-child list sent by the caller. For long chains or multiple systems, weigh verification cost, version propagation, and revocation semantics before supporting them.

## 10. Propagating delegation context across APIs and services

A request may only need to select the grant and object version:

```http
POST /expense-requests/expense-731/approve
Authorization: Bearer <actor-credential>
Idempotency-Key: <opaque-operation-key>
Content-Type: application/json

{
  "delegationId": "grant-042",
  "expectedRequestVersion": 7
}
```

This information is input selecting the relationship and target object. The server still extracts the actor from authentication, looks up the grant within the verified tenant, and reads request details from the authoritative source.

Do not add fields such as `effectiveRole: ADMIN`, `skipApproval: true`, or `onBehalfOf: lan` and use them as authorization decisions. If a representation field exists, it is meaningful only after being verified against a permitted relationship.

### User identity and service identity

One service calling another may need to represent both the represented principal and the executing service. Context must be created, forwarded, and verified through an authoritative mechanism; do not accept arbitrary headers from the internet as proof.

RFC 8693 describes token exchange and the `act` claim to identify the actor in certain JWT representations. This is a mechanism for representing delegation context, not a substitute for the business conditions of a grant. [RFC 8693, Section 4.1](https://www.rfc-editor.org/rfc/rfc8693#section-4.1).

If applying that RFC, nested previous actors in `act` are historical information; do not treat them as sources granting additional privilege at the consumer. Verifying business grant chains in the previous section relies on the application's own grant model and data, not on deriving privileges from historical actors inside a token. [RFC 8693, Section 4.1](https://www.rfc-editor.org/rfc/rfc8693#section-4.1).

For a specific protocol, verify issuer, audience, signature or equivalent protection mechanism, expiration, and other requirements of the credential in use. A token valid for authentication may still be rejected because the grant is out of budget, the request is in the wrong department, or the grantee is no longer eligible.

Context passed to downstream services should preserve the operation ID and source authority needed for checks, auditing, and deduplication. Do not forward full personal credentials to every service just to make a username field look right.

## 11. Audit: who acted, using which authority, on what content?

Auditing a delegated action must explain at least four layers:

1. **Identity:** actual actor, grantee, and executing service if any.
2. **Authority source:** grant ID/version, grantor or authority owner, source authority, and policy version.
3. **Target:** tenant, request, approval step, version, authoritative amount, and currency.
4. **Outcome:** allow or deny, committed state transition, consumed budget, and operation ID.

Distinguish the person submitting a grant proposal, the person actually authorized to issue it, and the person approving the grant if they are distinct principals. The UI may display "Minh approved under delegation from Lan", while the underlying data preserves separate identifiers for querying.

Events worth logging include proposal creation, grant approval or rejection, activation, scope changes, suspension, revocation, expiration, and significant usages. Decisions denied due to exceeded limits or wrong objects are also useful for abuse detection.

Auditing successful outcomes must be durably bound to the business-state-changing transaction. Attempt logs or denied decisions may require a separate write path so they are not lost on transaction rollback. Do not log every received request as "approved".

Do not replace the actor with the grantor in history. Do not rewrite old events when revoking a grant. Do not log passwords, tokens, or secrets to prove a user was logged in.

### Signals to monitor

- One actor attempting multiple grants that do not belong to them or probing multiple tenants.
- Multiple expenses near the per-action cap, with the same purpose or beneficiary, showing signs of splitting to evade limits.
- Grants being expanded and used immediately before revocation or expiration.
- Two seemingly independent approval steps that both rely on the same source authority.
- Successful usage after the authoritative revocation point that does not belong to a previously accepted commitment.
- Consumed budget mismatching committed approval decisions.

These signals require context for investigation and do not by themselves prove malicious intent. For example, expense splitting may require an aggregate business rule in addition to per-grant limits.

Read, search, and export permissions for audit logs must also follow tenant and authorized scopes. Delegation history can reveal personnel relationships, financials, and internal processes.

## 12. Testing business logic attack scenarios

Tests must verify the decision, request state, grant budget, and audit trail. Checking only for a `403` or `200` response is insufficient to catch double debiting or misuse of source authority.

| Scenario | Result to prove |
|---|---|
| Caller knows the grant ID but is not the grantee | Cannot use it; knowing an identifier does not grant authority |
| Minh alters `grantorId`, `tenantId`, or actor identity in the request | Does not alter verified identity sources and relationships |
| Grant matches grantee, but request belongs to a different tenant or department | Rejected, no data modified |
| Client sends an amount lower than the true amount | Checks and records based on authoritative request data |
| Grant is pending approval, client sets status to `ACTIVE` | Cannot activate outside permitted state transitions |
| Grantor has approval rights but lacks permission to delegate that authority type | Requested grant is not created or activated |
| Grantee lacks direct approval authority but is eligible to receive a grant | Not rejected solely for lacking direct permission, if model allows |
| Actor or authority owner is the request creator | Both non-self-approval guards of the example are enforced |
| Two approval steps use the same source authority | Not counted as independent if policy requires distinct sources |
| Two concurrent requests exceed remaining total budget | Only operations preserving invariants commit |
| Same operation is resent with the same key | One approval effect, one budget debit |
| Same key with a different request or grant | Rejected as intent conflict |
| Different key for an already-approved request | No new approval or debit created for the same step |
| Grant expired, status-update job has not run yet | Cannot be used for new effects |
| Revocation races with a grant usage | Outcome matches serialization point and revocation contract |
| Grantor loses source authority while grant still says `ACTIVE` | New usage is blocked under current-authority-dependent model |
| Grantor's source authority increases | Old grant does not automatically raise cap or widen scope |
| Amount, department, or beneficiary modified after approval | Old approval cannot be used outside permitted version and conditions |
| Redelegating when grant forbids redelegation | No valid child grant can be created |
| Two child grants duplicate parent budget | Blocked per chosen allocation or debit rule |
| Token still valid, grant revoked | Revocation policy is not bypassed merely because token is valid |
| Error after budget update but before recording approval | Both roll back; no half-completed debit |
| Error after commit before returning response | Retry produces no new effect; read permission on result is still checked |
| Worker receives duplicate of an already-accepted command | Payout or external side effect is not executed again |

### Quantitative concurrency scenario

Create a grant with a total budget of 10 million and 4 million used. Two distinct requests are each worth 4 million and satisfy all other conditions. Send two concurrent approval commands using the same grant.

In a model that does not wait for budget replenishment, the outcome must be:

```text
One request is approved, one request is rejected due to insufficient budget.
Final used_budget = 8 million.
Successful approval effects = 1.
Total new debit = 4 million.
```

Both succeeding with a used budget of 12 million is unacceptable. Test with real transactions and database connections to create genuine contention; mocks returning the same grant instance do not verify locking or conditional updates.

### Post-approval content modification scenario

Approve a 4-million request with a 5-million grant. Then attempt to change the request to 8 million or swap the beneficiary and run the payout step.

The system must detect that the version or material facts no longer match the approval and handle it per the re-approval policy. Merely checking `approved = true` and paying out would turn bounded delegated authority into approval of unreviewed content.

### Revocation scenario

Use a synchronization point in the test to pause a request just before it acquires processing rights on the grant. Let the revocation transaction commit first, then let the request proceed. The request must observe the revoked state and produce no new effect.

Test the reverse order as well, along with jobs already accepted into a queue. Expected outcomes must be based on the defined revocation contract, not inferred from accidental log timestamps emitted by two processes.

## 13. Design self-check questions

Before implementing delegated authority, the development team must be able to answer:

1. Who is the actual actor, who is the grantee, and which principal owns the source authority?
2. Is grant-creation permission checked separately from permission to perform the action?
3. How does the grant constrain action, object, tenant, time, and limits?
4. Which conditions depend on current authority, and which are independently granted commitments?
5. What eligibility status does the grantee need; is lack of direct permission genuinely a reason to reject in the chosen model?
6. Are the state machine, separation of duties, and independence of approval steps preserved under delegation?
7. What mechanism prevents budget overruns from concurrency or duplicate debits from retries?
8. Is approval bound to the version and material content of the object?
9. At which boundaries does revocation take effect, including caches, tokens, queues, and external systems?
10. If redelegation is supported, what prevents widening scope, extending duration, or duplicating budgets?
11. Can the audit trail prove who acted, using which grant, and based on which source authority?
12. Which tests prove these bounds still hold when requests are tampered with, replayed, run concurrently, or fail mid-way?

Delegated authority should only produce actions permitted jointly by the delegation relationship and business rules. When a system keeps actor identity, source authority, grant scope, and committed effects distinct, representation can be controlled, revoked, and traced clearly.
