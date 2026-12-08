# Duty separation principle

## 1. Lesson objectives

In the **Separation of Duties** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **separation of duties** — abbreviated as **SoD** — is the principle of preventing a single principal from controlling all conflicting stages of a sensitive business operation.

For example, the person who creates a payment request must not approve that same request. If the business requires an additional layer of control, the person who releases the payment may also need to be independent of both the creator and the approver.

The goal is to establish an authoritative and independent checkpoint before funds, access rights, data, or assets are altered. Having two different role names or two buttons is not sufficient to create this independence.

After this lesson, you will be able to:

- Distinguish SoD from least privilege, multi-step workflows, and step-up authentication.
- Choose the appropriate separation scope: at permission assignment, within a session, or based on the history of a business entity.
- Express invariants for creators, editors, approvers, and executors.
- Protect the rule against secondary accounts, delegation, impersonation, and alternate API paths.
- Enforce checks within transactions, bind decisions to the exact revision, and test related race conditions.

## 2. Why is allowing one person to perform every step a risk?

Consider the following workflow:

~~~text
Create payment request
    → verify content
    → approve
    → issue payment order
~~~

If the same person can create the content, confirm its validity, and then issue the payment order, a single mistake or compromised account can affect the entire workflow without encountering any independent check.

Some examples:

| Business operation | Potentially conflicting duties |
|---|---|
| Disbursement | Creating a payment and approving that same payment |
| Vendor management | Changing the payout account and approving a payment using the newly changed account |
| Access provisioning | Requesting permissions and self-approving the grant |
| Refunds | Proposing a refund and approving the refund for the related transaction |
| Inventory adjustment | Recording an inventory write-down and confirming that the adjustment is valid |
| Control management | Modifying an approval policy and then using the relaxed version for one's own request |

Separation does not guarantee that an approver will always catch every issue or that two people will not collude. It reduces the ability of a single principal to complete a controlled sequence of actions end-to-end on their own, while clarifying accountability and evidence.

For an approver to perform a meaningful check, the system must also show them the exact content, exact changes, and exact scope they are approving.

## 3. Distinguishing SoD from related controls

| Control | Core question | Why it does not replace SoD |
|---|---|---|
| Least privilege | Which permissions does a principal need to do their job? | A minimal permission set can still contain both creating and approving the same object |
| Multi-factor authentication | Did the user logging in prove their identity? | The same person authenticating twice is still the same person |
| Multi-step workflow | Which states does the business process pass through? | The same principal can walk through every state |
| RBAC | Which role is allowed to invoke which action? | One person may hold multiple roles or use multiple accounts |
| Object-level authorization | Is the principal allowed to act on this object? | It is still necessary to check which conflicting step they already performed on the object |
| Dual control/four-eyes | Does the action require the participation of two people? | Must specify which two people, performing which duties, and independent by what criteria |
| SoD | Which duties must not be controlled by the same principal within the chosen scope? | Requires combining the controls above to enforce |

Dual control is often one way to realize an SoD requirement, but not every SoD policy shares the same "two approval votes" structure.

For example, one creator and one independent approver already form two control roles. If a policy requires two additional independent reviewers, the total number of people and counting rules must be specified separately.

## 4. Identifying independent principals

### 4.1. Two userIds do not necessarily mean two people

Suppose Lan has:

~~~text
lan.employee → person-17
lan.finance  → person-17
~~~

Lan uses the first account to create a request and the second account to approve it. The following check will let it pass:

~~~java
if (!request.createdByUserId().equals(actor.userId())) {
    approve();
}
~~~

However, if the rule requires two different **people**, both accounts still belong to `person-17`.

You must identify the identity unit that matches the policy: typically a canonical `personId` managed by an authoritative identity source. Do not infer two different people from display names, email addresses, or logging in from two different devices.

The relationship between account and person must be stored and managed durably enough to still explain history when an account is renamed, locked, or an employee leaves the organization.

### 4.2. Nominal owner vs. actual initiator

An API may be called by a service account while the action was requested by an employee. If only `service-user` is recorded in `createdBy`, the system may lose track of the actual creator.

When a business process has these layers, you must distinguish:

- The authenticated account.
- The person actually controlling the operation.
- The effective identity when acting on behalf of someone.
- The source of delegation or impersonation authority.
- The technical identity of the service writing the data.

These fields must come from a trusted context and verified internal protocols, not from a client-supplied header or JSON field.

An automated service account recording a request must not by default be counted as an independent human to satisfy the required number of controls. If an automated control step is recognized by policy, the meaning of that step must be explicitly modeled.

### 4.3. Independence can be stronger than "different person"

Depending on the business domain, two people may also need to be:

- In different departments.
- Not in a prohibited direct reporting/approval relationship.
- Not the beneficiary or having a related conflict of interest.
- Representing two different sources of authority.
- Not jointly involved in creating the content under review.

Do not apply every one of these conditions to every system. Select and explicitly document the independence criteria that the business actually requires.

## 5. Scopes of separation

### 5.1. Separation at permission assignment

**Static Separation of Duties** places constraints at the authorization assignment step. For example:

~~~text
A person must not simultaneously hold the roles
PAYMENT_REQUESTER and PAYMENT_APPROVER
within the same controlled organizational scope.
~~~

The advantage is preventing the accumulation of conflicting permissions early. The limitation is that it can be too rigid if the same employee needs to create their own requests while being allowed to approve other people's requests.

To enforce this properly, all permission acquisition paths must be considered: direct roles, group-based roles, inherited roles, and delegation. Blocking only the direct ticking of two checkboxes fails to cover the remaining paths.

### 5.2. Separation at role activation in a session

In the RBAC model, **Dynamic Separation of Duties** can restrict which roles are activated simultaneously within a single session, even though an account may be assigned multiple roles.

For example, a session must not simultaneously activate two conflicting roles.

Session-level constraints are not enough to protect the rule "do not self-approve a request you created." A user can create a request in a previous session, log out, and then approve it in a later session if the system does not check business history.

### 5.3. Separation by object and action history

For business logic, a constraint such as the following is typically required:

~~~text
A person may create request A and approve request B,
but must not approve A if they have already performed a
conflicting duty on A or on the protected business context.
~~~

This is object/transaction-level and participation-history-based control. It can be combined with permission-assignment or session-based constraints, but requires dedicated historical data for enforcement.

Describe the exact scope instead of merely writing "apply dynamic SoD." The scope may be:

- A single request.
- A specific revision or line item.
- A business case containing multiple requests.
- A vendor profile change and its related disbursements.
- A reconciliation period or a shared resource.

If you only check `requestId` while conflicting duties span multiple related objects, a user can create a new object to bypass the control.

### 5.4. Selective combination

For example, a policy may:

- Prohibit permission administrators from self-approving permission grants for themselves.
- Allow employees to hold both creator and approver permissions within their assigned scope.
- Block approval if that person is the creator or a material editor of that same case.
- Require two independent departments for payments exceeding a threshold.

The combination must be intentional. A role-assignment rule does not automatically cover action history, and a request-level rule does not automatically prevent an administrator from elevating their own privileges.

## 6. Expressing policy as business invariants

The following example uses a payment case with an illustrative policy:

- One person may be granted both creator and approver permissions.
- Within the same business case, the creator and any material editor must not approve.
- A beneficiary is prohibited from approving a disbursement for themselves.
- One independent approver within the right scope and with sufficient authority limit is sufficient for the basic example.
- A decision is bound to a specific revision; approved content must not be modified directly.
- Automated payment execution after approval does not count as an additional independent human controller.

Let:

~~~text
b       = protected business case context
r       = revision under review
M(b)    = set of persons who created or materially edited the case content
A(b, r) = set of persons with a valid approve decision for revision r
B(b, r) = set of beneficiary persons prohibited from approving by policy
~~~

Core invariants:

~~~text
M(b) ∩ A(b, r) = ∅
B(b, r) ∩ A(b, r) = ∅
~~~

Execution conditions also require:

~~~text
sufficient valid decisions exist for revision r
∧ the revision being executed is strictly r
∧ the request has not been cancelled or invalidated
∧ other business conditions remain satisfied
~~~

SoD is part of the contract; it does not replace amount checks, object-level authorization, state checks, authority limits, or duplicate-execution prevention.

### 6.1. Who is included in the maker set?

Comparing only against `createdBy` can miss someone who changed the payout account, increased the amount, or switched the cost center.

In the example, `M(b)` includes:

- The actual initiator.
- Anyone who changed the amount or currency.
- Anyone who changed the beneficiary or payout details.
- Anyone who edited other material data listed by the policy.

Not everyone who adds a note or fixes a typo necessarily becomes a maker. It is necessary to define which types of changes create a duty conflict.

The example policy preserves material participation history across revisions within the same case. Creating a new revision does not erase previous participants. Other business processes may choose a different scope, but must prove that their scope-reset mechanism does not create a self-approval path.

### 6.2. Participation data must be recorded by the server

Do not accept a `makers` list from the client to make SoD decisions. A request could omit the creator's name or send a forged `personId`.

Every material creation/edit operation must record participation within the same transaction as the content change. It may store:

~~~text
businessContextId
requestId, revision
personId, authenticatedAccountId
participationType
changedFieldCategory
occurredAt
delegationOrImpersonationContext
~~~

This data must be protected from ordinary edit endpoints. Changing the owner, reassigning the handler, or changing the displayed `createdBy` must not erase the true origin.

If an identity error needs to be corrected, use an authorized correction workflow with an audit trail; do not allow users to delete participation records to become a reviewer.

### 6.3. Scope must remain stable across operation paths

If revisions, copies, or sub-requests actually belong to the same controlled case, link them to a durable, server-determined business context.

If a user only needs to clone a request to get a new `requestId` and wipe out creator history, a rule scoped by `requestId` chose the wrong scope.

Not every similar transaction should be merged together. Determining whether items belong to the same case must be based on clear business relationships, avoiding both leaving bypass paths open and blocking legitimate independent transactions.

### 6.4. Two people vs. three people is a policy decision

In a two-person model:

~~~text
Maker M ──creates──> Case
Checker A ──approves──> Case
Worker ──executes approved decision──> Payment
~~~

An automated worker is an execution mechanism, not a third person.

If an independent releaser is also needed, let the set of releasers be `E(b, r)`, and add:

~~~text
E(b, r) ∩ M(b) = ∅
E(b, r) ∩ A(b, r) = ∅
~~~

In that case, there must be a decision step by an authorized human releaser. Adding another service account to call the API does not satisfy a three-independent-person requirement.

## 7. A permission matrix is only the baseline layer

A simple matrix:

| Action | Maker | Approver | Releaser, if applicable | Worker |
|---|---|---|---|---|
| Create content | Baseline permission | Per role assignment | Per role assignment | Only through permitted flows |
| Edit material content | Baseline permission, valid state | If edited, becomes a conflicting participant | Same if specified by policy | Record true initiation source |
| Approve | No for cases participated in | Yes if independent and authorized | Per policy | Do not simulate human decisions |
| Manual release | Per policy | Per policy | Yes if SoD is satisfied | Not applicable as a human |
| Send authorized payment | Cannot self-bypass controls | Cannot self-bypass controls | Cannot self-bypass controls | Yes based on state and evidence |

The matrix indicates baseline permissions. Effective permission must combine:

~~~text
canApprove =
    basePermission
    ∧ objectScopeAllowed
    ∧ correctStateAndRevision
    ∧ authorityLimitAllowed
    ∧ notMaker
    ∧ notForbiddenBeneficiary
    ∧ remainingPolicyConditions
~~~

Do not write logic like:

~~~text
has role APPROVER or has role ADMIN then always allow approval
~~~

An overly broad allow branch can nullify all SoD conditions. Under typical example policies, an administrative role does not bypass independence constraints.

## 8. Enforcing the principle inside a transaction

### 8.1. All steps must observe the same business version

The approve flow must:

1. Authenticate the actor and resolve their canonical identity.
2. Read the right tenant and the right case.
3. Protect the revision, state, and participation history from concurrent modifications.
4. Check baseline permissions, object scope, and authority limits.
5. Check duty conflicts and beneficiary restrictions.
6. Record the decision bound to the reviewed content.
7. Update state, audit log, and next-step intent in the same transaction.

If participation history is read and another transaction modifies the content before the approval commits, the decision could be applied to data the approver was not permitted to approve.

### 8.2. Illustrative Java

The following code is an application-layer sketch with hypothetical repositories. It illustrates a direct checker without a separate releaser step.

Assumptions:

- The actor is a direct human approver; the sample flow does not accept service accounts or impersonation to make human decisions.
- All content edit and participation write operations use the same locking protocol on the case root.
- Repositories participate in the same transaction; exceptions trigger a mandatory rollback.
- No external payment calls occur inside this transaction.

~~~java
ApprovalResult approve(AuthenticatedActor actor, ApproveCommand cmd) {
    return transactions.required(() -> {
        access.requireDirectHumanApprovalSession(actor);
        var personId = identities.requireCanonicalPerson(actor);

        var request = requests.lockBusinessContextAndRequest(
                actor.tenantId(), cmd.requestId());

        access.requireCanApprove(actor, request);
        requireVersion(request, cmd.expectedVersion());
        requireRevision(request, cmd.expectedRevision());
        requireState(request, SUBMITTED);

        var policy = policies.requireApplicablePolicy(request);
        authority.requireApprovalLimit(personId, request, policy);

        var makers = participations.findMaterialContributors(
                request.businessContextId());
        duties.requireNotIn(personId, makers);
        duties.requireNotForbiddenBeneficiary(
                personId, request.approvalSnapshot(), policy);

        var decision = ApprovalDecision.approved(
                decisionIds.next(),
                request.id(),
                request.revision(),
                request.approvalSnapshotHash(),
                personId,
                policy.version(),
                clock.instant());

        decisions.insert(decision);
        request.markApproved(decision.id());
        requests.save(request);
        audit.insertApproval(actor, request, decision);
        outbox.insertApprovalGranted(request, decision);

        return ApprovalResult.from(request, decision);
    });
}
~~~

Duty checks must be mandatory validations; do not use Java `assert` because assertions may be disabled at runtime.

The hash binds the decision to the snapshot; the hashed data must have a canonical representation and include all material fields. The hash alone does not replace reading the right revision or checking authority.

Unique constraints, state/version checks, and transaction rules must prevent creating an extra decision for the same approval slot when the policy allows only one. If multiple slots exist, constraints must reflect that model rather than banning every second decision.

The example omits the idempotency receipt. When an API supports retries, the same key with the same payload must return the stored result without recording another decision; the same key with a different payload must be detected. State checks are still required so that two different keys do not turn into two valid executions.

### 8.3. Edit flows must participate in the same protection mechanism

Locking only at approve time is insufficient. Material edit flows must also:

~~~text
Lock the same case/request root
    → check version and whether state allows editing
    → create a new revision if needed
    → record the editor's identity in participation
    → update approval round validity according to policy
    → commit together with content changes
~~~

In the example, `APPROVED` content cannot be edited directly. Making changes requires going through a controlled reopen/amendment command before execution steps render changes unsafe.

Do not reopen an already-disbursed payment simply by flipping its status back to `DRAFT`. At that stage, any side effects already produced must also be handled.

### 8.4. Race between edit and approve

Suppose Binh is a reviewer and simultaneously attempts to modify the amount and approve via another request.

If edit wins:

~~~text
revision increments
Binh is recorded in the set of material editors
approve for the old revision is rejected
approve for the new revision is also rejected by SoD
~~~

If approve wins:

~~~text
decision is bound to the approved revision
ordinary edit commands cannot overwrite an APPROVED revision
~~~

The two commands must be serialized, or one side must detect a conflict. Both reading `SUBMITTED` and both succeeding against stale data indicates an incomplete protection protocol.

## 9. Protecting the principle across all execution paths

### 9.1. Hiding buttons in the UI is not enough

Users can send HTTP requests directly, use an outdated client, or call batch/import endpoints. SoD checks must reside in the business processing layer shared by all execution paths.

Places to review include:

- Create, edit, submit, approve, and execute endpoints.
- Bulk APIs or data imports.
- Workers and scheduled jobs.
- Customer support tools and admin consoles.
- Migration flows or operational tools with write privileges.
- Internal integrations calling on behalf of users.

There is no need to duplicate the same check across every controller if a single shared command handler is properly protected. However, you must verify that no alternate write path bypasses that handler.

### 9.2. Delegation does not erase conflicts

Suppose Mai creates a request. Reviewer Hung delegates approval authority to Mai:

~~~text
Mai is the maker.
Mai holds a delegation to perform the checker duty.
~~~

If policy prohibits the maker from approving, delegation must not turn Mai into an independent checker. Both the delegated permission and SoD conditions must be satisfied.

Two reviewers delegating to the same person also do not by default constitute two independent controllers. If policy requires multiple independent sources of authority, the relationship of delegation sources must also be evaluated, not just who clicked the button.

Store the actual actor, the source of authority, and the object being approved so decisions can be evaluated properly.

### 9.3. Impersonation must preserve the controller's trace

Support staff may log in as a user via a controlled feature. If they create a request through account A and then approve it using their own account, a system that only looks at the "effective user" can miss that it is the same controlling person.

There are two design options depending on policy:

- Disallow making approval decisions during an impersonation session.
- Support acting on behalf of others while storing both the actual identity and the effective identity, applying conflict checks to all relevant principals.

Do not allow the client to self-declare the actual identity to bypass checks. This data must be verified at the authentication boundary and propagated across services via trusted mechanisms.

### 9.4. Do not lose provenance through service accounts

A service may process a command initiated by An:

~~~text
An → API → worker-service → request record
~~~

If business policy considers An the maker, the participation record must preserve that relationship. Recording only `worker-service` and allowing An to approve violates the policy.

For genuinely automated requests, such as scheduled jobs, define:

- Which authority permits creating the request.
- Who is allowed to modify the generation configuration.
- Which individuals are prohibited from approving related requests.
- Whether independent control is required for configuration changes.

Do not assign a fake human as the maker merely to satisfy a table schema; nor assume "system-generated" means there are no conflicts to evaluate.

### 9.5. Changing handlers does not change history

The following operations must not automatically erase `M(b)`:

~~~text
changing owner
transferring handling department
replacing the assigned approver
cancelling and reopening a round
creating a new revision within the same case
~~~

If a policy allows resetting the conflict scope, it must be a governed and audited decision, not a side effect of updating a display field.

### 9.6. Separation can span multiple objects

For example, one person updates a vendor's bank account and then approves a disbursement. The disbursement request might have been created by someone else, so checking only the request's `createdBy` still lets it pass.

If policy considers those two duties conflicting, link:

~~~text
payment request
    → beneficiary profile version
    → payout detail change event
    → actor who performed the change
~~~

At approval time, check the relevant history according to the policy scope. At execution time, use the exact approved snapshot/version of payout details rather than automatically reading the "latest value" and sending money to a different account.

The hash or snapshot protects the approved content; conditions on who changed the details protect separation of duties. These two layers answer two different questions.

## 10. Shortages, exceptions, and operational privileges

### 10.1. Lack of independent people does not mean skipping the check

If no eligible checker can be found:

- Keep the request in a pending or assistance-needed state.
- Find a replacement through a policy-approved routing path.
- Re-verify the replacement's scope, authority limit, and independence.
- Do not auto-approve on timeout.
- Do not reduce the required headcount simply because one person holds multiple roles.

A higher job title or the `ADMIN` role does not automatically resolve a duty conflict. That person can still be the maker or the beneficiary.

### 10.2. Exceptions must be explicitly modeled

Some business processes may require an emergency mechanism. If the product allows it, define separately:

~~~text
When it may be used:
Who may activate it:
Object scope and limits:
Duration:
Which independent controls remain mandatory:
Evidence and justification:
Notification and post-use review:
How validity is revoked:
~~~

If an exception genuinely permits one person to perform normally conflicting duties, it must record that the control level was relaxed under an exception policy. A subsequent audit does not turn the event into a preventive independent check that occurred prior to execution.

Avoid a client-controlled bypass flag or a special account that can skip all rules without leaving evidence.

### 10.3. Protecting the control mechanism itself

Application-level SoD cannot protect itself against a principal with unrestricted authority to modify business data, policies, and audit logs.

Depending on the operational model, restrict direct write permissions, govern policy changes, and protect logs/audit trails from those who can influence the business transactions. For example, a policy author must not self-approve and apply changes that weaken controls for their own case.

Legitimate operational actions must also record who acted, the reason, the target object, and before/after versions. A "quick fix" script setting `APPROVED` must not become an out-of-band approval path.

## 11. Testing separation of duties invariants

The examples below serve as a guide for building tests during implementation. This lesson does not require running a complete system to understand the principles.

### 11.1. Scenario matrix

| Scenario | Expected result to verify |
|---|---|
| Person holding both maker and checker roles approves a case they created | Rejected by SoD |
| That person approves an independent case created by someone else | May be accepted if all other permissions and conditions hold |
| Maker logs out and logs into a new session to approve | Still rejected based on business history |
| Maker uses a second account sharing the same `personId` | Not counted as an independent person |
| Non-creator who edited the amount or payout account approves | Rejected if included in the policy's material editor set |
| Only added a non-material note | Handled according to change classification; does not become a maker unless policy requires it |
| Change owner or displayed `createdBy` then approve | Does not erase the conflicting origin |
| Create a revision/clone within the same case | Does not automatically lose related participation history |
| Delegated reviewer is the maker | No valid decision produced |
| Created via worker then initiator approves | Checks true source identity, not just the service account |
| Approve through an impersonation session | Blocked or fully checked according to chosen policy |
| Admin is the maker and calls the approve endpoint | Cannot bypass SoD in normal flows |
| Call execute API before sufficient decisions exist | Produces no business side effects |
| Concurrent content edit and approve | Only a valid ordering or conflict; never approves the wrong revision |
| Decision insert succeeds but mandatory audit fails | Both decision and state roll back |
| Retry after lost response | Does not create an extra decision or payment order |
| No independent checker available | Waits on a valid routing path, does not auto-pass |
| Editor of a bank profile approves a disbursement using that version | Blocked if policy defines this as a conflict |

### 11.2. A discriminating identity test

Setup:

~~~text
account-maker   → person-A
account-checker → person-A
independent-B   → person-B
~~~

Execution:

1. Create the case using `account-maker`.
2. Log in with `account-checker` and call `approve` directly.
3. Verify it is rejected, no new decision exists, and state is unchanged.
4. Log in with `independent-B` having valid permissions/scope/authority limit.
5. Approve the same revision.
6. Read back in a new transaction and verify the decision belongs to `person-B`.

This test catches the bug of comparing `userId` when the true unit of independence is `personId`.

Do not check only the HTTP status. Verify in the database that no `decision`, `outbox`, or business side effect exists from the rejected attempt.

### 11.3. Testing an editor becoming a checker

Setup: A creates the case, B has edit and approve permissions, and C is an independent checker.

~~~text
A creates revision 1.
B changes the amount and creates revision 2.
B attempts to approve revision 1.
B attempts to approve revision 2.
C approves revision 2.
~~~

Expected results:

- Approving revision 1 is rejected due to stale data.
- B approving revision 2 is rejected due to material editing participation.
- C can approve revision 2 if all conditions are satisfied.
- The final decision is bound to the exact amount and payout details of revision 2.

### 11.4. Concurrency testing

Use two independent transactions/connections and coordinate them so `edit` and `approve` contend on the protected data.

After both finish, read back:

~~~text
current revision
case status
editor participation
approved decision and snapshot
outbox for the next step
~~~

There must never be a state where the amount changed while the decision still counts for old data, or where an editor contributed content yet still counted as an independent checker.

Transaction tests must run against an appropriate real storage engine. Merely mocking a repository and asserting `requireNotIn` was called does not prove race conditions are prevented.

### 11.5. Sequence testing

In addition to individual endpoints, test sequences such as:

~~~text
create → change owner → self-approve
create → switch role → self-approve
create → log out → secondary account → approve
create → cancel → reopen same case → self-approve
create → service updates on behalf → initiator approves
edit bank profile → approve related disbursement
~~~

After every accepted action, SoD invariants must still hold. Steps like changing roles, sessions, or owners may be valid individually, but must not erase history needed to check subsequent steps.

## 12. Auditing to explain accountability and detect bypass paths

Audit logs should help answer:

- Who actually created or materially edited the content?
- Which person was the account identity linked to at that time?
- Who approved, and via direct permission or delegation?
- Which revision, snapshot, and policy version was the decision based on?
- When rejected for a duty conflict, which condition was violated?
- Was there a reopen, reassignment, or exception used?

Do not log authentication credentials or payment secrets merely for tracing convenience. Trails must be sufficient to substantiate decisions and protected by appropriate access controls.

Patterns worth monitoring include repeated self-approval attempts via alternate accounts, owner changes just before approval, delegation concentrated back toward makers, or frequent operational commands setting status directly. These indicators require investigation in context and do not automatically prove malicious intent.

## 13. Design questions to settle upfront

1. Which specific duties conflict?
2. Is the unit of independence an account, a person, a department, or an authority source?
3. Is the check scope a session, a request, a revision, or a case spanning multiple objects?
4. Who counts as a material content participant?
5. How is that history recorded and protected alongside the data?
6. How do delegation, impersonation, service accounts, and operational flows preserve true identity?
7. What content is a decision bound to, and what happens when content changes?
8. How are edit, approve, and execute prevented from overtaking each other concurrently?
9. When no independent person is available or an exception is needed, how are state and control levels represented?
10. Which tests prove the rule remains intact across session switches, account switches, and alternate endpoints?

An enforceable separation of duties policy must clearly state **who may not combine which duties, over what scope, and based on what history**. Thereafter, every path that modifies data or executes business logic must uphold that constraint.
