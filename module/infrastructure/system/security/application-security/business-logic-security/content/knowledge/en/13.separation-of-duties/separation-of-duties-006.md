# Duty exception approval

Separation of duties requires that conflicting actions not be controlled by the same principal. For example, the person who creates a payment order must not self-approve their own order; or the person who prepares a transaction must not simultaneously be the one releasing it to an external system.

In practice, an assigned person may be absent or a workflow may need handling under special conditions. If the system solves this by turning on a check-bypass flag for administrative accounts, exceptions become a permanent bypass around business rules.

A safe exception must be an authorized decision: waiving **which rule**, for **whom**, on **which object and content**, for **what duration and usage count**, with **what additional controls**. All remaining checks stay enforced.

This lesson belongs to the **Separation of Duties** chapter in business logic security. The focus is requesting, approving, and consuming controlled exceptions; never treat an emergency excuse or an audit trail as automatic authorization for a violation.

## 1. Identify the exact rule needing an exception

Two forms of separation may appear:

| Form | What is being controlled | Example |
|---|---|---|
| By permission assignment | Never simultaneously grant conflicting capabilities to one principal per policy | Not holding both policy-admin and policy-change-approval privileges together |
| By action on an object | One person may hold multiple permissions but must not perform a conflicting combination on the same transaction | Order creator does not self-approve that same order |

An exception for one action on one transaction should not be implemented by granting a broad extra role across all transactions. Conversely, an exception on permission assignments may require a dedicated identity-governance workflow rather than skipping checks at an endpoint.

### 1.1. Running example

A payment workflow has independent controls:

1. The creator prepares the payment content.
2. Another authorized person approves that content.
3. The releaser sends the approved order to the payment system.
4. Normal policy requires the creator and releaser to be two different people.

Employee H is the creator and holds baseline release permission within their assigned scope, but the object-level rule prevents H from releasing an order H created. The order has already been approved by an independent person, while the regular releaser is unavailable. H requests permission to release that one specific order.

The illustrative exception waives only the rule:

```text
PAYMENT_MAKER_CANNOT_RELEASE
```

It does not waive the rule that the creator cannot self-approve the content. An authorized person D, independent of H and conflicting principals per policy, reviews the exception.

```text
Payment content approval
    + exception approval allowing creator to release
    + remaining execution checks
    → only then may the release command be accepted
```

These are two separate decisions. Having a separation-of-duties exception does not mean the payment has been approved, released, or settled successfully.

## 2. Classifying waivable and non-waivable conditions

An exception record must not mean "skip all guards." Policy must specify which conditions may be waived and which remain mandatory.

| Condition | Waivable by exception in the example? |
|---|---|
| Creator and releaser must be different people | Yes, if it is the exact rule permitted by exception policy |
| Caller must be authenticated | No |
| Exact tenant and permitted object access | No |
| Caller holds baseline permission to request release | No |
| Content has been validly approved | No |
| Revision, amount, currency, and beneficiary must match | No |
| No duplicate release of the same business operation | No |
| Current state permits release | No |
| Transaction and data consistency must hold | No |

This table reflects the example policy, not a fixed list for every organization. What matters is that waivability is explicit, typed, and enforced server-side.

### 2.1. Invariants of the exception mechanism

1. Nobody self-approves an exception they benefit from or control against defined independence rules.
2. An exception applies only to rules on the permitted waiver list.
3. Object, content version, principal, and action must match the approved scope.
4. Time validity and usage count are checked right at the point of use.
5. Approving an exception produces no business side effects outside the decision's scope.
6. Rejected, expired, or revoked requests must never be used as valid authority.
7. Concurrency and retries must not increase the permitted usage count.
8. Every meaningful change leaves an audit trail linked to the actor and supporting basis.

Exceptions cannot prevent every form of collusion. They establish a clearer authority boundary and verifiable evidence instead of letting one person bypass rules without limits.

## 3. Designing the exception request

An exception request must contain enough information for the approver to assess risk and for the system to verify later.

| Category | Required details |
|---|---|
| Rule | Separation-of-duties rule code to be waived |
| Target | Tenant, object type, ID, and content version |
| Principals | Requester, exception beneficiary, and represented person if any |
| Action | Specific operation, e.g., releasing a payment order |
| Business bounds | Amount, currency, beneficiary, or related constraints |
| Timing | Start time, expiration time, and the milestone at which bounds apply |
| Usage | Maximum usage count and how one usage is identified |
| Justification | Situation, why normal routing failed, and supporting references |
| Additional controls | Monitoring, reconciliation, or required independence conditions |

A server-sealed scope may be interpreted as:

```text
Beneficiary: H
Object: payment PAY-410 of tenant A
Content: revision 12
Action: RELEASE_PAYMENT
Waived rule: PAYMENT_MAKER_CANNOT_RELEASE
Amount and currency: matches approved content
Beneficiary: matches snapshot revision 12
Maximum uses: 1
Validity: within policy-accepted window
```

Do not use a scope of "all future payments" when the approver only intends to resolve one transaction.

### 3.1. Proposed inputs are not authoritative scope

Clients may propose a duration or specify who needs to act. The server must constrain them per policy and pull authoritative business data to finalize the decision.

Fields such as these never create authority on their own:

```json
{
  "ruleId": "ALL_RULES",
  "status": "APPROVED",
  "approvedBy": "director-01",
  "skipAuthorization": true,
  "maxUses": 999999
}
```

Use separate DTOs for request, approval, and usage commands. Never bind the entire request body onto an entity capable of writing status, approver, or granted limits.

### 3.2. Justification informs the decision; it does not replace it

Strings like "urgent," "manager approved by phone," or "customer waiting" may serve as review context. They do not satisfy approval authority on their own.

Conversation or document references may be stored as supporting basis per policy, provided source and version are identified. Never treat a free-text string entered by the requester as proof a manager actually approved.

## 4. Who is authorized to approve exceptions?

This permission should be a distinct capability in the authorization model. Someone authorized to approve routine transactions is not necessarily authorized to relax separation-of-duties rules.

The system must verify:

- Authority over the exact exception type and tenant, unit, project, or transaction scope.
- Authority limit or risk tier the approver is allowed to handle.
- Independence from both the requester and the exception beneficiary.
- Delegation, representation, and conflict-of-interest relationships defined by policy.
- Required headcount of independent people if the exception requires quorum.
- Permission validity at the decision timestamp against an authoritative policy source.

### 4.1. Independence by principal, not only by account

Two accounts may belong to the same person. A service may execute on behalf of a user. Different username strings do not prove two independent principals exist.

When policy requires independence by human or organizational principal, resolve identities via a trusted source and check representation relationships accordingly. Never rely on a client-supplied `personId`.

When requester A and beneficiary H differ, both relationships may matter. Blocking only H from self-approving while letting A self-approve their own submitted proposal may still violate policy.

### 4.2. Administrators are not automatically exempt from independence

If an administrative role can edit policy, grant exceptions, consume them, and delete trails, the approval mechanism loses its meaning.

Identify conflicting administrative privileges, policy-change paths, and special-privilege handling. Never add an `isAdmin` check by default to skip all independence checks.

## 5. Lifecycle and validity of an exception

A minimal model may include:

| State | Meaning |
|---|---|
| `PENDING` | Awaiting review; exception privilege not yet granted |
| `APPROVED` | Grant decision recorded; usage conditions must still be verified |
| `REJECTED` | Request was declined |
| `CANCELLED` | Request was withdrawn or ended before granting |
| `REVOKED` | Granted privilege was revoked by authority |
| `EXHAUSTED` | Permitted usage count has been fully consumed |

Expiration may be represented by an `EXPIRED` state or computed from timestamps. Either way, never wait for a background job to flip state before stopping acceptance.

A grant labeled `APPROVED` is not necessarily usable right now:

```text
Usable(grant, action, actor, subject, T) =

    grant is validly approved
    AND not revoked or invalidated per policy
    AND validFrom <= T < expiresAt
    AND usedCount < maxUses
    AND actor and subject match scope
    AND action and rule match scope
    AND content and business limits still match
    AND current active policy still accepts that grant
```

### 5.1. Approved bounds must not be edited directly

After approval, changing the beneficiary, target object, rule, window, or usage count alters the meaning of the granted authority. It requires an authorized amendment or re-issuance workflow, not an arbitrary update operation.

If a pending request's content is modified, already-collected decisions must be handled per request revision. Never take signatures or decisions for a narrow scope and attach them to a broader scope.

An approver may be permitted to narrow scope per policy. The granted scope must be explicitly persisted and communicated accurately; never derive it from initial proposal fields that were later modified.

### 5.2. Policy changes after issuance

Distinguish the policy version used at issuance from the acceptance rules at usage time.

For example, a grant was issued under a policy allowing exceptions for a certain order type. Later, the organization suspends all exceptions for that order type. Retaining an old `policyVersion` alone does not permit continued use.

The system must define how grants retain validity, get re-evaluated, or are invalidated when policy changes. Never inadvertently mix half of the old conditions with half of the new conditions.

## 6. Exception review workflow

A processing flow may include:

1. Authenticate and verify permission to review the specific request.
2. Load the request, source content, and policy data within an appropriate consistency scope.
3. Verify the request is still pending, revision matches, and it has not been withdrawn or past review deadline.
4. Confirm the rule to waive is on the permitted waiver list.
5. Verify the approver has sufficient authority and is independent of conflicting principals.
6. Evaluate justification, scope, duration, limits, and additional controls.
7. Record the decision; issue the grant only once all required independent decisions are met.
8. Save audit, policy metadata, and idempotency outcome in the same transaction.
9. Notify after commit; never execute the payment automatically merely because a grant was issued.

```mermaid
flowchart TD
    A[Scoped exception request] --> B[Check permissions and waivable rule]
    B --> C{Approver authorized and independent?}
    C -->|No| D[Reject or escalate per policy]
    C -->|Yes| E[Evaluate scope and additional controls]
    E --> F{Required decisions met?}
    F -->|Not yet| G[Continue waiting]
    F -->|Met| H[Record issued grant and audit]
    H --> I[Re-verify at point of use]
```

### 6.1. Multi-person approval and duplicate decisions

If an exception requires two independent people, two clicks by the same person do not constitute two approvals. Two accounts linked to the same principal also do not satisfy the condition by default.

Bind decisions to the exact request revision and validate the eligible principal set. Two people acting concurrently must not produce two separate grants for the same request if the model allows only one.

Request locks or versioning, grant uniqueness constraints, and transactions must work together. Per-request idempotency alone does not resolve two differently keyed requests contending concurrently.

### 6.2. When no independent person is available

In a small team, no eligible person may currently be on duty. That is a policy and operational staffing problem, not a reason for code to let the requester approve.

You can escalate to another principal per defined rules, defer the operation, or use a pre-authorized emergency mechanism. Never fall back to a default rule of "if nobody is available, let admin approve everything."

## 7. Checking at the exact point of use

Checking only at grant issuance is insufficient. Between issuance and usage, transaction content, baseline permissions, policy, or grant status may have changed.

A layered approach:

```text
Mandatory non-waivable checks
    → evaluate remaining separation-of-duties conflicts
    → if needed, locate a grant matching each waivable conflict precisely
    → verify time bounds, usage count, and active policy
    → accept the operation and consume the grant atomically
```

Avoid logic like:

```java
// Dangerous: existence of a grant disables all remaining guards.
if (hasAnyApprovedException(actor)) {
    releasePayment(payment);
}
```

A grant only waives the named violations within the approved scope. If any mandatory condition or uncovered conflict remains, the action must be blocked.

### 7.1. Java example on the exception-needed branch

The snippet is Java-syntax pseudocode illustrating the enforcement boundary. Data ports, transactions, and policies are not a standalone runnable implementation.

```java
ReleaseAccepted releaseWithException(
        ReleaseCommand command,
        ActorContext actor) {

    return transactions.required(() -> {
        // Lock ordering when touching both: payment first, grant second.
        Payment payment = payments
                .findForUpdate(actor.tenantId(), command.paymentId())
                .orElseThrow(ResourceNotFound::new);

        authorizer.requireReleaseAccess(actor, payment);

        CommandClaim claim = commandLog.claimOrReplay(
                actor, "RELEASE_PAYMENT",
                command.idempotencyKey(), fingerprintOf(command));

        if (claim.isCompletedReplay()) {
            return claim.savedReleaseAccepted();
        }

        payment.requireVersion(command.expectedVersion());

        // Includes state, approved content, amount, payee,
        // and conditions that exceptions must never waive.
        basePolicy.requireNonWaivableConditions(payment, actor);

        DutyAssessment assessment = dutyPolicy.evaluate(payment, actor);

        DutyExceptionGrant grant = exceptionGrants
                .findForUpdate(actor.tenantId(), command.exceptionGrantId())
                .orElseThrow(ExceptionGrantNotFound::new);

        Instant decisionTime = decisionClock.nowAfterLocks();

        exceptionPolicy.requireUsableFor(
                grant, assessment, payment, actor,
                Action.RELEASE_PAYMENT, decisionTime);

        String executionId = executionIds.newId();

        int consumed = exceptionGrants.consumeIfAvailable(
                grant, decisionTime);

        if (consumed != 1) {
            throw new ExceptionGrantUnavailable();
        }

        int changed = payments.markReleaseRequestedIfUnchanged(
                payment, executionId);

        if (changed != 1) {
            throw new ConcurrentChange();
        }

        executions.insert(
                executionId, payment, grant.id(), claim.commandId());

        audit.appendExceptionUsed(
                grant.id(), payment.id(), executionId, actor.userId());

        outbox.appendReleaseRequested(executionId);

        ReleaseAccepted result = new ReleaseAccepted(executionId);
        commandLog.complete(claim, result);
        return result;
    });
}
```

Required contracts:

- This branch is for actions genuinely needing an exception. Conflict-free actions can take the normal path without unnecessarily consuming a grant.
- `assessment` comes from authoritative data and policy, never from a client-supplied list of violations.
- `requireUsableFor` accepts only when every waivable conflict is covered by the grant and no non-waivable rule fails; it also checks tenant, beneficiary, action, object, revision, limits, and validity.
- All write paths follow the corresponding locking protocol or concurrency control mechanism. Locking the payment row does not automatically lock an external policy source.
- `decisionClock` represents an authoritative time source at the post-lock check milestone; never use client time or blindly reuse an old timestamp captured before waiting for locks.
- Grant consumption, release status, execution record, audit, outbox, and command result share the same transaction in this design.
- `transactions.required` returns results externally only after commit; failures must roll back changes inside the transaction.
- `ReleaseAccepted` proves the release command was accepted under contract; it does not prove the payment system has already settled it.

The command fingerprint must cover `payment`, requested `grant`, `version`, and semantically significant fields. Reusing the same key while swapping the grant or target object must never receive a replay of a different command.

## 8. Timing, revocation, and usage counts under concurrency

### 8.1. Do not wait for expiration jobs

Suppose a grant expires at 10:30, while the expiration sweep job runs at 10:35. A new command arriving at 10:32 must still be blocked.

The check must compare authoritative time against the validity window:

```text
validFrom <= decisionTime < expiresAt
```

Explicitly decide the semantics of expiration:

| Milestone | Policy question to answer |
|---|---|
| Request approval | May the approver accept the request at this timestamp? |
| Accepting usage command | Does the grant still permit opening a new operation? |
| Starting external execution | May an already-queued command begin after the deadline? |
| Completing execution | Must legitimately started work stop upon expiration, and can it be stopped? |

The code example above checks validity when accepting the local release command. If policy requires the command to start in the external system before the deadline, the worker must check the execution's deadline and conditions prior to the point of no return.

Never let queuing accidentally turn a short-lived exception into an indefinite waiting privilege. Conversely, workers must not consume the grant a second time for the same execution merely because delivery is being retried.

### 8.2. Conditional consumption

An illustrative write:

```sql
UPDATE duty_exception_grant
SET used_count = used_count + 1,
    state = CASE
        WHEN used_count + 1 >= max_uses THEN 'EXHAUSTED'
        ELSE state
    END,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :grant_id
  AND state = 'APPROVED'
  AND version = :expected_grant_version
  AND valid_from <= :decision_time
  AND expires_at > :decision_time
  AND used_count < max_uses;
```

Placeholders are bind parameters. This statement reinforces validity and usage counts; matching principal, object, rule, and content must still be properly verified within the consistency boundary.

- Exactly one row: the grant is consumed inside the transaction; commit of the full operation is still pending.
- Zero rows: do not accept a new command based on that grant; do not proceed with release.
- More than one row: identity or query assumption is broken; roll back and investigate.

If the subsequent business step fails before commit, incrementing `used_count` must also roll back. Never let a grant lose a use when no execution was accepted, nor record an execution without recording grant usage.

### 8.3. Revocation concurrent with usage

Revocation must coordinate with grant usage. If revocation committed before the usage command read protected state, the new command must be blocked.

If the usage command committed first, subsequent revocation does not automatically undo an in-flight or externally applied transaction. Policies are needed for queued executions, cancellation cutoffs, and compensating workflows if any.

Never describe a "revoke" feature as if it can reverse every side effect already incurred. The contract must state whether it blocks new commands, whether it blocks queued commands, and which component enforces that.

### 8.4. Retries and unknown-outcome errors

After commit, the client may lose the response. Retrying the same command must be recognized before guards meant for fresh usages.

A grant already in `EXHAUSTED` state may still correspond to a valid replay of an accepted execution. Returning the old result does not grant an extra use. The caller still needs permission to access the result under current policy.

If an external system times out, never decrement `usedCount` to allow creating another execution. The first command may have already executed. Reconcile using the stable operation ID and retry per the delivery contract.

Command idempotency must accompany the payment's release invariant. Two different grants or two different idempotency keys must never double-release the same transaction simply because each grant individually still has remaining uses.

## 9. Additional controls must match the accepted risk

An exception alters a defense layer. Additional controls must be specified in the decision and backed by concrete enforcement components.

| Illustrative control | Purpose |
|---|---|
| Single object and single revision | Prevents expansion to other transactions or new content |
| Small usage count per approved need | Limits reuse |
| Meaningful validity window | Reduces how long the exception privilege exists |
| Preserve the reviewed beneficiary | Blocks swapping recipients after obtaining an exception |
| System-enforced limits | Prevents usage beyond granted value |
| Notification to independent oversight | Enables timely detection and intervention |
| Post-execution reconciliation | Verifies actual outcome matches the authorized execution |
| Monitoring exception request frequency | Detects an abnormal workflow turning into routine practice |

Do not default every exception to the same duration or limit. Numbers must derive from need, risk, and organizational policy.

A control written only in a justification text box with no enforcement mechanism provides no guarantee. For example, if supervisor confirmation before release is required, make it a mandatory workflow gate—not an optional email.

### 9.1. Preventing privilege accumulation across multiple exceptions

Multiple small grants can combine into broad power if the system ignores relationships between them. For example, someone requests an exception to edit policy and then requests an exception to self-use that policy.

Define prohibited combinations or those requiring higher approval tiers. When limits apply to aggregate value or count over a time window, enforce them over the true aggregate scope; locking individual grants alone does not protect total usage.

### 9.2. Repeated exceptions signal workflow governance issues

If the same situation continually needs exceptions, review staffing assignments, on-call coverage, or workflow design. Never auto-renew because "last time was approved."

Past decisions are only historical reference. New grants must still check content, permissions, and active policy per contract.

## 10. Handling emergencies

An emergency mechanism may exist if pre-authorized and defined by the organization. It must specify incident types, eligible objects, waivable rules, limits, and always-mandatory conditions.

Distinguish:

| Mechanism | Nature |
|---|---|
| Pre-use approved exception | Independent decision granting specific scope before the operation |
| Pre-defined emergency activation | Using a pre-bounded, pre-authorized special privilege with explicit activation criteria |
| Post-incident review | Assessing whether privilege usage was appropriate and whether follow-up action is needed |

If an emergency mechanism allows acting before per-case independent approval, audit logs must accurately record that mechanism was used. Never log it as if another person had pre-approved it.

Post-event review can ratify usage per policy or conclude a violation occurred. It does not change the timestamp at which approval evidence actually existed.

Non-waivable conditions in the model must still hold. An API accepting a client-sent `emergency=true` flag does not become an authoritative emergency mechanism.

If no policy exists for a situation, the system should not invent a fallback allowing every operation. Handling must follow authority and operational procedures defined by the organization.

## 11. Auditing and explaining exceptions

History must link at least three entities:

```text
exception request and decisions
    → grant with issued scope
    → actual execution that consumed the grant
```

Important event groups include requesting, scope editing, approving or rejecting, issuing, revoking, model-defined expiration, usage, and execution outcome.

A usage record may contain:

```json
{
  "eventType": "DUTY_EXCEPTION_USED",
  "tenantId": "tenant-A",
  "exceptionRequestId": "DER-220",
  "grantId": "DEG-221",
  "ruleId": "PAYMENT_MAKER_CANNOT_RELEASE",
  "beneficiaryId": "person-H",
  "actorId": "account-H1",
  "paymentId": "PAY-410",
  "contentRevision": 12,
  "executionId": "EXE-330",
  "usageOrdinal": 1,
  "grantPolicyVersion": "duty-exception-policy-4"
}
```

Authoritative values must be determined by the server. When delegation or service accounts are involved, store both the real identity and the appropriate representation link.

### 11.1. Issuance and usage are two distinct milestones

An issued but unused grant differs from a consumed grant. A consumed grant also does not prove the payment system settled it.

Record execution outcomes separately so the count of approved exceptions is never mistaken for the count of executed transactions.

Success audits must stay consistent with the business transaction. Blocked attempts need an appropriate write path so they are not lost on rollback; logged and returned details must respect access scope.

### 11.2. Investigative questions to answer

- Who requested, who benefited, and who actually used it?
- Who approved, and what evidence shows they were authorized and independent?
- Which rule was waived, and which conditions remained mandatory?
- Was the granted scope modified after the decision?
- At usage time, was the grant valid, within usage count, and matching content?
- Did any execution duplicate usage or run without an appropriate grant?
- Did revocation occur before or after execution acceptance?
- How were the actual outcome and additional controls confirmed?

Access logs, read privileges, and history exports must also be protected. Never let someone authorized to use exceptions simultaneously alter or delete trails to hide usage.

## 12. Testing exception abuse paths

### 12.1. Scenario matrix

| Scenario | Outcome to verify |
|---|---|
| Requester self-approves own exception | Rejected per independence rule |
| Beneficiary uses another account to approve | Evaluated by trusted principal and identity links |
| User authorized to approve transactions but not exceptions | Grant not issued |
| Request to waive a non-waivable rule | Rejected; never downgrades conditions |
| Grant covers release only, caller tries to self-approve content | Grant does not carry over to another action |
| Grant matches object but wrong revision or beneficiary | Usage rejected |
| Grant belongs to another tenant or person | Unusable and leaks no out-of-scope data |
| Request scope edited after a decision | Does not reuse old decision for new content against policy |
| Before `validFrom` or after `expiresAt` | Blocked at point of use even if sweep job has not run |
| Revoked grant | Blocked for new usages per defined consistency boundary |
| Two approvers are the same principal | Not counted as an independent quorum |
| Valid grant exists but lacks baseline permission or content approval | Non-waivable conditions still block action |
| Two differently keyed commands contend for last grant use | At most one execution accepted using that use |
| Replay exact committed command after grant exhausted | Returns old execution after access check; consumes no extra use |
| Two different grants attempt to release the same payment | Payment invariant still prevents duplicate release |
| Client sets an emergency flag itself | Does not substitute for policy activation criteria |

### 12.2. Concurrency and fault-injection points

Critical integration cases:

1. **Approval vs. request edit:** decision binds only to the revision actually reviewed.
2. **Usage vs. revocation:** outcome reflects consistent ordering; never admits a new use after an effective revocation.
3. **Two concurrent usages:** only one consumption wins when one use remains.
4. **Usage vs. payment edit:** never releases new content using a grant issued for an old revision.
5. **Failure after incrementing usage count but before inserting execution:** consumption rolls back as well.
6. **Failure after inserting execution but before audit or outbox:** local transaction rolls back; no partial side effect is published.
7. **Commit succeeds then response lost:** retry returns the saved execution.
8. **Timeout in external system:** reconcile the same execution; never refund a use and spawn a second operation.
9. **Lock wait crosses expiration boundary:** timestamp checked must obey the chosen semantics.

Lock and transaction tests require storage matching deployment characteristics. A mock returning a valid grant proves nothing about protection across two transactions.

### 12.3. Verifying what must remain unchanged on rejection

For a blocked usage command:

```text
usedCount is not incremented as an accepted success
no new release execution is created
payment is not transitioned to released state by the failed command
no release-request outbox event is created
no false success audit is written
no external system call is made from the rejected branch
grant scope is not mutated to make the command look valid
```

Valid grants or executions from prior commands must remain intact. Rejecting a second attempt must never erase history of the first.

For a rejected issuance command, verify no new valid grant exists, the requester's privileges did not increase, and the request did not end up partially `APPROVED`.

### 12.4. Testing expiration semantics

Create a short-lived grant in the test environment and explicitly verify:

- Command accepted before expiration.
- New command arriving right on the expiration boundary.
- Command acquiring the lock after expiration despite starting to wait beforehand.
- Execution already accepted, but worker processes it after expiration.
- Revocation while execution is queued and while execution has already started.

Expectations must match the validity milestone published by policy. If expectations for the last two scenarios cannot be defined, the exception mechanism's contract is still incomplete.

## 13. Applied exercise

Design an exception for a scenario where a creator needs to release a payment order that someone else approved.

1. Identify the waived rule and list the non-waivable conditions.
2. Design the request, decision, and grant as clearly scoped data structures.
3. Specify who is authorized to approve and which relationships make them insufficiently independent.
4. Choose limits for object, revision, action, beneficiary, duration, and usage count.
5. Describe how a new policy or a beneficiary edit affects already-issued grants.
6. Diagram the transaction consuming the grant and accepting execution; indicate lock ordering.
7. Define handling for replay, revocation, timeout, and already-queued commands.
8. Select enforceable additional controls and required audit data.
9. Write one test case for self-approval via delegation and one for two concurrent commands consuming the final use.

A controlled exception must explain why a specific rule is relaxed in a specific situation, who had authority to accept it, and how the system bounded usage. Granted access should suffice for the reviewed need while remaining invariants stay enforced at execution time.
