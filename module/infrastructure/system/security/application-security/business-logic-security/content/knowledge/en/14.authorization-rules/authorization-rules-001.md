# Action authorization: controlling permissions by business action

## 1. Lesson objectives

In the **Authorization Rules** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **action authorization** is deciding whether a subject is allowed to perform **a specific business action** on the target object and within the current context.

The central question is:

> Is this subject allowed to perform this action on this object, given the current values and conditions?

For example, a staff member may view a refund request but cannot approve it; may approve requests within a limit but cannot issue a payout instruction; may cancel a draft they created but cannot cancel an amount that has already been paid.

After this lesson, you will be able to:

- Define actions by business intent rather than only by HTTP method or CRUD permissions.
- Combine action permissions with object scope, tenant, parameters, and mandatory conditions.
- Separate authorization decisions from business preconditions while fully enforcing both.
- Place checks inside the execution flow to avoid bypasses via other APIs, field updates, or concurrent processing.
- Test permissions using cases that change actions, swap objects, alter parameters, replay requests, and invoke bulk operations.

## 2. Logging in, viewing data, and acting are different questions

| Question | Example | What is not yet proven |
|---|---|---|
| Authentication: who is the caller? | Employee Lan's identity has been authenticated | Lan is allowed to approve refunds |
| Object access: can this object be accessed? | Lan can view refund R within her assigned scope | Lan can edit, cancel, or approve R |
| Action authorization: is this action permitted? | Lan is allowed to approve R within her limit | R is in a state that can be approved |
| Business preconditions: can it run right now? | R is SUBMITTED and has no decision yet | Content might violate amount rules if not checked |
| Invariants: does the resulting state remain valid? | Refund limit is not exceeded | Other actions are also authorized |

A request may produce a business effect only when it satisfies all relevant layers.

Having the APPROVER role is also not enough: the reviewer might belong to a different tenant, fall outside the object scope, lack sufficient limit, or be the creator blocked by a self-approval prohibition policy.

## 3. Actions must express business intent

### 3.1. CRUD permissions are often too broad

An API might use POST for every command:

~~~text
POST /refunds
POST /refunds/{id}/submit
POST /refunds/{id}/approve
POST /refunds/{id}/cancel
POST /refunds/{id}/execute
~~~

All use POST, yet the actions create different obligations and risks. Conversely, the same approve action can be invoked via REST, GraphQL, or an internal tool.

A business permission set could be:

~~~text
REFUND_CREATE
REFUND_READ
REFUND_EDIT_DRAFT
REFUND_SUBMIT
REFUND_APPROVE
REFUND_REJECT
REFUND_CANCEL_PENDING
REFUND_EXECUTE
REFUND_EXPORT
~~~

Specific names depend on the project. The point to preserve is that each permission corresponds to an intent clear enough to check and audit.

### 3.2. “Allowed to edit” does not mean “allowed to approve”

The following generic update pattern easily opens a privilege escalation path:

~~~json
{
  "status": "APPROVED",
  "approvedBy": "another-user",
  "amount": 1000
}
~~~

If a PATCH endpoint only checks REFUND_EDIT and binds the entire payload onto the entity, someone allowed to edit a draft can perform an approve action through the status field.

Fields representing business decisions such as approvedBy, approvedAt, approvedAmount, paidAt, and transition states must be set by the corresponding command.

Narrow DTOs help constrain the data the caller can decide. For example, an approve command only accepts id, expectedVersion, and an idempotency key; the approved amount is taken from the stored revision protected on the server.

### 3.3. The server determines the action that actually runs

Do not authorize based on an action field sent by the client and then execute a different operation:

~~~text
Client declares action = READ
    → server checks READ permission
    → payload or execution branch actually performs APPROVE
~~~

If an API accepts a command type in the body, the server must map it to the supported action set, check the right permission, and run only the matching handler. Unrecognized values must be rejected before any effect occurs.

Permission checks must bind to the actual action, not to a convenient label that the caller can alter.

## 4. Modeling an authorization decision

It can be expressed as:

~~~text
Decision = authorize(subject, action, resource, context, parameters)
~~~

Where:

- subject: the authenticated identity and related authority source.
- action: the business intent determined by the server.
- resource: the target object or authoritative scope.
- context: the active tenant, policies, delegation, time, and related data.
- parameters: values that affect the scope or magnitude of the action.

An illustrative policy:

~~~text
permit =
    activeSubject
    ∧ actionCapabilityGranted
    ∧ tenantMembershipValid
    ∧ objectScopeAllowed
    ∧ actionParametersAllowed
    ∧ mandatoryRestrictionsSatisfied
~~~

Then:

~~~text
canExecute =
    permit
    ∧ currentBusinessPreconditions
    ∧ invariantCanBePreserved
~~~

State can be evaluated within the policy or checked as a precondition in the domain layer. Regardless of how code is organized, ensure that both permissions and state conditions are evaluated before producing effects.

### 4.1. Decisions must handle missing data

Internal outcomes can distinguish:

| Outcome | Meaning | Behavior at the enforcement point |
|---|---|---|
| Permit | Sufficient basis to grant permission per policy | Continue validation and execute business logic |
| Deny | Grounded reason to disallow | Produce no effect from the action |
| Indeterminate | Missing data or unable to evaluate | Do not default to Permit |

For example, an authorization service failing to respond does not mean the actor is allowed to approve. The system may return a temporary error or keep the work pending, but it must not let the business flow proceed with a default allow value.

An exception mechanism, if required by the product, must be specified as a separate policy; it must not emerge from catching an exception and returning true.

### 4.2. Combining permissions must not drop mandatory constraints

A person may receive permissions through multiple roles. Policy must state clearly how they combine.

In this example, any valid grant source may satisfy actionCapabilityGranted, yet all mandatory conditions such as tenant, object scope, limits, and self-approval prohibition must still hold.

Do not write:

~~~text
hasRole(APPROVER) OR hasRole(ADMIN) OR passesAllBusinessRestrictions
~~~

That expression lets one role nullify the remaining restrictions. Technical administration privilege does not implicitly grant approval or payout authority.

## 5. Policy example for refunds

Assume the system has these functional groups:

- Support staff create and handle requests within their assigned scope.
- Approvers have individual approval limits and scopes.
- Payout workers have a service identity and limited execution permissions.
- Auditors have reporting/data export permissions according to policy.

These are illustrative roles, not rules applicable to every enterprise.

| Action | Required permission and scope | Illustrative business preconditions |
|---|---|---|
| CREATE | Create permission on target payment/order within tenant | Payment is eligible to open a request; amount is valid |
| READ | View permission on the object and corresponding fields | Object exists and does not exceed access/retention policy |
| EDIT_DRAFT | Edit permission on the specific draft and allowed field set | Currently DRAFT; revision/version still matches |
| SUBMIT | Submit permission within assigned scope | Currently DRAFT; required data is complete |
| APPROVE | Approval permission for the object, sufficient limit, no conflict of duties | Currently SUBMITTED; revision matches; remaining refund limit is sufficient |
| REJECT | Reject permission per reviewer policy | Currently SUBMITTED; appropriate reason |
| CANCEL_PENDING | Pre-approval cancellation permission per policy | Currently DRAFT/SUBMITTED with no payout effect yet |
| EXECUTE | Service permission for the payout step of the assigned operation | Valid approval exists; amount and object match |
| EXPORT | Export permission for the right dataset, rows, and columns | Filters and volume meet product rules |

The table chooses a narrow cancellation policy for illustration. If the product allows cancellation after approval or while payout is in progress, separate commands and workflows are needed to resolve reservations, uncertain outcomes, and reversal obligations.

### 5.1. Create permission checks the target scope

At CREATE time, the refund object does not exist yet. Checks cannot be skipped because “there is no resource yet”.

The resource used for the decision can be the original payment, order, customer account, or target tenant. It is necessary to verify that the actor is permitted to create requests on that exact scope and that submitted references are valid.

Do not allow someone to create a refund in their own tenant while pointing paymentId to another tenant.

### 5.2. Read permission does not automatically include export permission

Export often accesses many objects, many fields, and can take data outside the controlled UI. It requires corresponding action permission and data scope.

Someone who can view a single refund is not automatically allowed to download all refunds of the organization. Row filtering and column restrictions must also apply to reports, downloadable files, and background queries.

## 6. Data used for authorization decisions must be authoritative

### 6.1. Do not let the caller self-declare subject and scope

Fields such as actorId, approvedBy, role, or isAdmin in the body are not proof of authorization.

The server takes the subject from the verified authentication context. If a user selects an active tenant, the server must confirm membership and corresponding scope; a tenantId in the URL or body does not grant membership on its own.

Similarly, an amount in an approve request must not be used to check limits if the actual operation approves a different amount stored on the refund.

A typical bug:

~~~text
Client sends amount = 1000.
Policy sees 1000 is below the limit and permits.
Handler approves the actual amount 50000000 in the database.
~~~

Policy and handler must refer to the same object, the same revision, and the same execution parameters.

### 6.2. Role is one input, not the entire decision

A decision can use:

- Verified roles and capabilities.
- Actor relationship with the object or organizational unit.
- Per-action limits.
- Active assignment or delegation.
- Creator/beneficiary identity.
- Object state, revision, and classification.
- Contextual conditions specified by policy.

RBAC can provide baseline permissions, additional attributes restrict scope, and relationships with the object determine manipulation capability. It is not mandatory to pick a single model to express every condition.

### 6.3. Actual actor and delegated authority

For acting-on-behalf-of operations, preserve the actual actor, the effective identity, and the authority source being used.

A delegation permitting READ does not automatically permit APPROVE. Delegation for one object or limit must not expand to other objects or larger amounts.

An internal calling service account must also hold permission for the specific action and scope. That a request originates from an internal network is not sufficient basis to permit a payout.

## 7. Placing checks at the business enforcement point

### 7.1. Edge checks and execution-time checks

A gateway or middleware can authenticate and enforce coarse permissions like “allowed to access the refund API group”. The application/domain layer holds the data needed to decide a specific action on a specific object.

An architecture can separate:

~~~text
Authentication
    → identify trusted subject

Application command handler
    → load object and required data
    → request authorization decision

Policy evaluator
    → compute Permit/Deny from action, resource, context

Domain + repository
    → check business rules, write data with concurrency protection

Audit/outbox
    → persist evidence and intent of subsequent effects
~~~

Class names and layering depend on the project. What must be proven is that no path produces effects before or outside the check point.

The UI may use allowedActions to display appropriate buttons. That list reflects only a single evaluation snapshot; the handler must still re-check when the command arrives.

### 7.2. Every entry point must enforce the same permission semantics

REFUND_APPROVE may be invoked from:

- REST endpoints.
- GraphQL mutations.
- Admin tools.
- Batch jobs.
- Business integrations.
- Error recovery flows.

Route them through a shared protected command or business service. If separate execution paths exist, they must enforce the same permission rules and corresponding invariants.

A legacy endpoint that still allows status updates can nullify a new approve endpoint no matter how thoroughly the new endpoint is checked.

### 7.3. Java illustration of an approve action

The code below is an application-layer sketch with hypothetical repositories and services. It is not a standalone program.

Assumptions:

- actor holds the verified identity and active tenant.
- Refund belongs to a fixed payment; all related write paths follow a shared lock order.
- Policy facts are loaded from an authoritative source meeting the system's freshness guarantees.
- Repositories, audit, and outbox participate in the same transaction.
- Exceptions force a rollback; the transaction returns success externally only after commit.

~~~java
ApprovalResult approve(AuthenticatedActor actor, ApproveCommand cmd) {
    return transactions.required(() -> {
        var route = refunds.findRoutingInfo(
                actor.activeTenantId(), cmd.refundId())
                .orElseThrow(NotFound::new);

        var payment = payments.lockForUpdate(
                actor.activeTenantId(), route.paymentId());
        var refund = refunds.lockForUpdate(
                actor.activeTenantId(), cmd.refundId());
        requireSameParentAndTenant(refund, payment);

        var facts = policyFacts.requireFor(
                actor, Action.REFUND_APPROVE, refund);

        authorization.requirePermit(
                actor, Action.REFUND_APPROVE, refund, facts);

        requireVersion(refund, cmd.expectedVersion());
        requireState(refund, SUBMITTED);
        refundRules.requireApprovable(refund, payment);

        long amount = refund.requestedAmountMinor();
        var decisionId = decisionIds.next();

        payment.reserveExact(amount);
        refund.approve(
                actor.personId(), amount,
                clock.instant(), decisionId);

        payments.save(payment);
        refunds.save(refund);
        audit.insertApproval(
                actor, refund, decisionId, facts.policyVersion());
        outbox.insertRefundApproved(decisionId, refund);

        return ApprovalResult.from(refund);
    });
}
~~~

In the sample flow:

- Action is fixed by the handler as REFUND_APPROVE.
- Policy checks approval permission, scope, limits, and restrictions like self-approval prohibition on the loaded refund itself.
- expectedVersion prevents deciding on a revision that has changed.
- refundRules checks monetary state, amount, and remaining refundable limit.
- Locking the payment protects the shared resource, not just the refund's own state.
- Domain methods modify only the fields the command is permitted to affect.
- No external payout call has happened yet; approve only creates internal state and obligations per contract.

Policy Permit does not replace business checks. Conversely, a refund with a valid amount does not replace the authorization decision.

### 7.4. Why checking outside the transaction can be wrong

Example:

~~~text
T1: Policy reads amount = 10 million and permits.
T2: Another command changes amount to 100 million.
T1: Handler approves the current amount without checking version.
~~~

T1 used an authorization decision for data different from the data being approved.

Protect facts affecting the decision using appropriate mechanisms: locks, versions, conditional updates, or another consistency protocol. The decision may need to be bound to action, objectId, revision, and critical parameters.

A local transaction cannot lock an external authorization service on its own. If limits or permissions can change concurrently, define the effective point in time and a read/verification mechanism satisfying that guarantee.

Do not claim immediate permission revocation if the system actually relies on claims or caches valid for a period of time.

## 8. Field-level and parameter-level permissions of an action

### 8.1. The same action may have different scopes

For example, with EDIT_DRAFT:

~~~text
Support staff:
  may edit reason and supporting documents
  may not arbitrarily change paymentId or beneficiary

Operations adjustment staff:
  may edit amount within permitted bounds and states
  must produce corresponding revision/audit
~~~

Do not merely check “allowed to edit object” and apply every field in the payload.

Dedicated commands can be used for critical intents, such as ChangeRefundAmount, rather than a generic update accumulating exceptions.

### 8.2. Compute authoritative values on the server

For prices, discounts, fees, limits, or approved amounts:

- Distinguish client-proposed values from server-accepted values.
- Validate data sources and business relationships.
- Check permissions against the exact value to be stored/executed.
- Bind the decision to the revision containing those values.
- Do not allow changing another field to indirectly expand the effect.

For example, an actor allowed to change a refund reason is not allowed to switch paymentId to a higher-value transaction, even if amount stays unchanged.

### 8.3. Quantity and target-set limits

Permission to adjust one object does not implicitly allow adjusting a thousand objects or an entire tenant.

If policy sets limits per execution, per day, or per object group, evaluate against the corresponding scope and protect counters under concurrent execution.

Checking each element independently does not guarantee an aggregate limit. Conversely, a valid aggregate does not prove the actor has permission on every element.

## 9. Batch, asynchronous processing, idempotency, and caching

### 9.1. Permissions in bulk operations

For batch approve, you must:

1. Identify the complete target set that will actually be processed.
2. Check action and scope for every object.
3. Check aggregate limits/constraints if any.
4. Define all-or-nothing success or per-item results.
5. Record state, audit, and receipts according to that contract.

Do not authorize only the first item and reuse the outcome for the entire batch. Also do not silently skip unauthorized items and return “all approved”.

If the API supports per-item results, returned information must still adhere to policies against disclosing out-of-scope objects.

### 9.2. Work executed after the request ends

A job must record the intent, target, revision, and appropriate authority source. Workers check execution conditions per asynchronous job policy rather than indefinitely trusting an allowed=true flag from job creation time.

Clearly define:

- Which permissions are evaluated when accepting the job.
- Which conditions must be re-checked at execution time.
- Which service identity and delegation scope the worker uses.
- If the initiator loses permission, whether pending work continues or stops under which rule.

Recording a real payment outcome that has already occurred differs from requesting permission to create a new payout. Locking out the initiator does not permit ignoring financial reality; the system must record it and handle obligations according to the appropriate state.

### 9.3. Replays must also check permission to access the result

Idempotency protects against duplicate effects; it does not grant permissions.

Receipts should be scoped by tenant, designed subject/scope, action, and key, and bound to a command fingerprint. Distinguish the same intent with the same key from a different object or parameter.

When returning a previous receipt, verify the caller is currently allowed to view that result. Do not return data solely because they know the key.

If a receipt only returns the outcome of a completed command, create no new effects. If the system genuinely resumes incomplete work, apply current execution conditions per the job contract.

### 9.4. Authorization decision caches need scope and validity bounds

A cache key containing only userId and role can misapply permissions across tenants, actions, or objects.

Facts influencing a decision can include action, tenant, resource, revision, policy version, permission version, delegation, and parameters. Caching must reflect these dependencies or cache only more stable facts and recompute the final decision.

Expiration/invalidation rules matching revocation requirements are necessary. A TTL alone does not ensure revoked permissions take effect immediately.

An allowedActions list sent to the UI is also a snapshot; it must never be treated as an indefinite execution license.

## 10. Denying permission must prevent effects

### 10.1. No business mutations from a blocked action

A request rejected before execution must not leave behind:

- A refund state transition.
- Consumed reservations or limits.
- A successful approve/reject decision.
- An outbox payout request for the blocked action.
- An export file or job able to keep executing on the caller's behalf.
- Sensitive information returned outside permitted scope.

A security log of the attempt may be recorded for monitoring. It differs from an audit proving a business action succeeded.

Do not create the job first and only then check whether the user is allowed to create the job. A worker could start processing during that gap.

### 10.2. Distinguish permission errors from business conflicts

Result categories should be distinguished in the API contract:

| Situation | Illustrative representation |
|---|---|
| No accepted authentication | Authentication required, typically 401 per API mechanism |
| Authenticated but not permitted for the action | Permission denial, typically 403 |
| Object does not exist or existence must not be disclosed | May use 404 per consistent policy |
| Permitted, but version/state changed | Business conflict, may use 409 |
| Unable to evaluate permission due to dependency error | Appropriate processing/temporary error, not default allow |

These are contract design examples, not a requirement that every business error share the same code.

Do not return details such as another tenant's name, amounts, or internal state to someone without permission to know about the object. Full reasons can be logged internally with appropriate access controls.

### 10.3. Permit and “executed” are two distinct events

Policy may return Permit yet the transaction later rolls back due to version conflict or exhausted refund limit.

Audit must distinguish:

~~~text
authorization evaluated to permit
command accepted
business change committed
external effect confirmed
~~~

Do not use a single “authorized” log line as proof that a refund was paid out. Conversely, a missing response to the client does not prove the command failed to commit.

## 11. Testing action-based authorization

### 11.1. Building a test matrix

One way to organize is to choose independent dimensions:

~~~text
Subject:
  permitted / lacking permission / disabled

Action:
  read / edit / submit / approve / execute / export

Resource:
  in scope / same tenant but out of scope / different tenant

Parameters:
  valid / exceeds limit / modifies disallowed field

State/version:
  matching / mismatched / stale data

Context:
  direct / delegation / service / authorization data unavailable
~~~

There is no need to blindly test the entire Cartesian product. Choose combinations likely to uncover privilege bypass paths and critical policy boundaries.

### 11.2. Abuse scenario matrix

| Scenario | What must be verified |
|---|---|
| Has READ but calls APPROVE | Rejected; no state change or reservation |
| Has EDIT_DRAFT and sends status=APPROVED | Cannot produce approve effect via field update |
| Has APPROVE but calls EXECUTE | Cannot issue payout solely with approval permission |
| Is request owner and also has reviewer role | Still blocked if policy prohibits self-approval |
| Changes refundId to an object in same tenant but out of scope | Cannot access or act outside scope |
| Changes tenantId in URL/body | Does not gain permission in the new tenant |
| CREATE points paymentId outside permissions | Does not create unauthorized link or refund request |
| Sends small amount in approve while stored data has large amount | Policy evaluates the actual amount to be approved |
| Modifies paymentId, beneficiary, or approvedBy via generic DTO | Cannot alter data outside action permissions |
| Sends unsupported command/action | Rejected before effects |
| Calls legacy endpoint or GraphQL instead of main endpoint | Same permission rules still apply |
| Batch includes one out-of-scope object | Follows all-or-nothing/partial contract; does not silently succeed |
| Export using permission sufficient only to view one object | Cannot obtain broader dataset or disallowed columns |
| Cache holds Permit for another tenant/action | Does not misapply decision |
| Permission or delegation expires/revokes | Behaves per specified freshness/revocation guarantee |
| Authorization service unresponsive | No effect via default allow |
| Two competing commands alter amount/version | Cannot apply stale data's Permit to new data |
| Retry with same key after commit | No extra decision, reservation, or payout effect |
| Another person knows idempotency key | Cannot read receipt or act outside permissions |
| Worker receives job outside assigned scope | Does not execute merely because message came from internal queue |

### 11.3. Tests must observe data after the command finishes

Example: an actor with only REFUND_READ attempts to approve a SUBMITTED refund.

A meaningful test checks:

~~~text
Before:
  refund = SUBMITTED
  payment reserved = R
  no decision/outbox for the attempt

Execution:
  invoke approve action as actor with only READ

After:
  response reflects rejection per contract
  refund remains SUBMITTED
  reserved remains R
  no new approval decision
  no new approval outbox
  no payout instruction
~~~

Re-read in a fresh transaction to confirm persistent state. A unit test that merely mocks authorization and verifies it was called does not prove the endpoint truly lacks a write path before the check.

For denied tests, a security log may appear by design; do not conflate it with the “no success audit” assertion.

### 11.4. Testing against actual executed parameters

Suppose Hung can approve up to 30 million VND and has scope for the object. The refund stores an amount of 50 million VND.

Client sends:

~~~json
{
  "expectedVersion": 7,
  "amount": 1000
}
~~~

The sample approve API does not let the client choose amount. The appropriate outcome is rejecting the unsupported field or ignoring it per published contract, and evaluating permission against 50 million.

Never approve 50 million because 1000 was authorized. Never silently overwrite the amount to 1000 to sneak under the limit without a valid content-editing command.

Also test right at the limit boundary and immediately above the boundary. With multiple currencies, use the defined conversion policy rather than merely changing the currency symbol on the same number.

### 11.5. Testing authorization and concurrency together

Create a 20 million refund at version 7; Hung has a 30 million limit.

Coordinate two commands across independent transactions:

~~~text
Command A: Hung approves against version 7.
Command B: A valid actor edits the refund to 50 million,
           if state and policy permit editing.
~~~

The outcome must correspond to a valid serialization order:

- B wins: new data/version is observed and A cannot use a stale decision to approve 50 million.
- A wins: B cannot overwrite approved content through a normal edit path.

Separate permission tests and locking tests can both pass yet miss bugs if the two mechanisms protect different facts. This test case confirms the authorization decision and the approved data are genuinely bound together.

## 12. Common design mistakes

| Pattern | Risk | Fix |
|---|---|---|
| “Logged in means allowed to call API” | Any account can run sensitive actions | Check specific action and scope |
| Authorize only by HTTP method | Lumps create, approve, execute into one POST/write permission | Use business actions |
| EDIT permission can update every field | State skipping, forged approver, swapped links | Narrow commands/DTOs and field-level permissions |
| Policy reads client parameter, handler uses another value | Limit bypass or object swap after authorization | Evaluate against authoritative execution data |
| Check at UI/gateway then trust all handlers | Secondary endpoints or internal flows bypass rules | Enforce at the command that actually creates effects |
| Has ADMIN role so skip conditions | Bypasses scope, limits, and separation of duties | Keep mandatory constraints in applied policy |
| Authorize one element for entire batch | Manipulates out-of-scope objects | Check every target and aggregate constraints |
| Catch policy error and return true | Dependency failure becomes an escalation path | Indeterminate results must never auto-Permit |
| Cache keyed only by userId | Confuses permissions across actions/tenants/objects | Proper cache scoping and invalidation |
| Knowing receipt key grants viewing result | Cross-user data leakage | Check current permission and receipt scope |
| Create job or call service before authorizing | Effects already occurred despite denied response | Check before committing intent/effects |
| Use stale data without lock/version | Decision no longer valid at write time | Bind decision to protected facts |

## 13. Auditing a granted or denied action

Useful information may include:

~~~text
correlationId / commandId
authenticated subject and actual actor
tenantId
actual action
resourceId, resourceVersion/revision
policyVersion and authority source
decision: permit / deny / indeterminate
internal reasonCode
command outcome: committed / rejected / rolled back
transitionId or operationId if generated
~~~

Do not log full payloads, tokens, or sensitive payment details. Parameters proving limit compliance must be handled according to retention and access policies.

Monitoring can help detect an actor repeatedly probing unauthorized actions, swapping objectId/tenantId, hitting secondary endpoints, or replaying payloads with sensitive fields. Interpret signals in context to distinguish integration bugs from abuse.

## 14. Specification template for an action

Before writing an endpoint, you can complete the following contract:

~~~text
Business action name:
Supported subjects:
Target object or scope:
Authoritative data used for decision:

Baseline permission/capability:
Tenant and object scope conditions:
Parameter, limit, and field conditions:
Mandatory constraints, including separation of duties if any:

State/version preconditions:
Permitted effects:
Fields that must remain unchanged:
Post-execution invariants:

Check point and concurrency protection mechanism:
Handling of Permit/Deny/Indeterminate:
Batch, async, replay, and cache rules if applicable:
Audit and errors returned to caller:
Privilege bypass cases to test:
~~~

## 15. Self-check questions

1. Why might someone who can view a refund still not be allowed to approve or export it?
2. When creating a new object, which resource is used for permission checking?
3. How can a generic update endpoint bypass approve permissions?
4. If policy reads amount from the request while the handler reads amount from the database, what can go wrong?
5. Which facts must stay stable from authorization time until commit time?
6. When an authority source fails, why must missing data never be treated as Permit?
7. Under what circumstances can an idempotency key replace an authorization check? Explain why the answer must distinguish deduplication from authorization.
8. How do your batch APIs and background jobs currently check permissions across all targets?

A verifiable action authorization rule must bind **the right subject, the right action, the right object, and the right data to be executed**. That authorization must be enforced where effects are created and preserve its semantics across different endpoints, workers, or retries.
