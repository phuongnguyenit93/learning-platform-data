# Policy recheck — re-evaluating policy before business decisions

A user allowed to act when opening a screen may no longer be allowed when clicking save. A request eligible for approval when enqueued may no longer satisfy policy when a worker executes. In the meantime, permissions may be revoked, limits may change, content value may increase, or a new rule may take effect.

**Policy recheck** is re-evaluating policies and relevant facts at a defined execution boundary. It is not merely calling the same function again with old data, nor simply loading a new policy version number while keeping the prior `allowed=true` result.

In the **TOCTOU Defense** chapter, this lesson presents how to use policy recheck to protect object-level permissions, state machines, and business invariants. The focus is binding the fresh evaluation result to the exact action, content, and write point, even across transactions, retries, or background workers.

## 1. A once-valid decision may no longer have sufficient basis

Suppose Mai is allowed to approve purchase requests up to 100 million VND. Mai opens request PR-101 worth 80 million; the UI displays the Approve button.

Afterward, two independent changes can occur:

```text
Case A:
  PR-101 content stays unchanged.
  Policy lowers Mai's approval limit to 50 million.

Case B:
  Policy keeps the 100 million limit.
  Request content is edited to 150 million with a new revision.
```

In both cases, the earlier allow result is insufficient to approve the current content. Checking only the request version partially detects Case B, but fails to detect the policy change in A. Checking only the policy version also fails to detect that the request content changed in B.

A re-evaluated decision must use both the exact rules and the data to which those rules apply:

```text
Decision = Evaluate(
    effective_policy,
    current_subject_facts,
    action,
    current_object,
    proposed_change,
    related_facts,
    decision_context
)
```

If any critical input is missing, the result may carry a “fresh” label yet still rest on stale facts or wrong context.

## 2. What does a recheck include?

Policy in this lesson is the rule set determining who may perform which action on an object and under what conditions. State checks, business validity, and data constraints still need explicit specification, whether implemented inside or alongside the policy engine.

| Fact category | Examples | When can an old decision become invalid? |
|---|---|---|
| Identity and current permissions | Account, membership, roles, department scope | Account locked, permission revoked, or scope changed |
| Effective policy | Limits, separation of duties, approval tiers | New version published or effective timestamp reached |
| Current object | Tenant, owner, amount, status, revision | Object moved across departments, edited, canceled, or handled by someone else |
| Proposed change | Fields to edit, target scope, target state | Payload differs from preview or yields unauthorized outcome |
| Related objects | Vendor, supporting documents, reservation, budget | Relationship or usage right is no longer valid |
| Decision context | Deadlines, purpose, step-up auth conditions | Expired or required conditions no longer met |

Re-evaluation does not mean reloading every table in the system. Identify the exact dependency set that truly affects the decision, then read, verify, and protect that set per contract.

### An unchanged policy still needs fresh facts

For example, the rule “cannot self-approve requests you created” may stay unchanged for months. Yet if the requester or delegation relationships on the object change, the result still needs recomputing.

Conversely, unchanged object data does not mean the old result remains valid: a new policy may require an extra approval tier or forbid a transaction type.

## 3. Choosing boundaries that require re-evaluation

An early check is useful for UX and fast failure detection. It does not automatically authorize every subsequent step.

| Boundary | What must happen on the execution side |
|---|---|
| Open screen → submit write command | Check command permissions and conditions; do not trust UI button state |
| Preview → apply import | Evaluate each object and actual candidate at commit unit |
| Enqueue → worker execution | Use bound actor and tenant, and evaluate current required conditions |
| Failed attempt → retry | Re-read and recompute needed facts; do not keep old allow flags |
| Hold slot → consume reservation | Verify exact reservation, subject, generation, expiration, and usage conditions |
| View content → approve | Bind decision to exact reviewed revision and applicable rules |
| Commit intent → emit external effect | Determine whether effect is retained from prior decision or needs fresh check |

Required boundaries depend on command semantics. There is no need to add a recheck call on every line of code. The goal is never using a result outside the validity scope guaranteed by the system.

### Explicitly choose current policy vs. retained snapshot

The default in this lesson's approval example is using the policy effective at decision time. If the product intentionally retains a version—such as rules of an accepted quote—there must be a concrete contract on scope, expiration, and invalidation cases.

Retaining prices or quote rules does not automatically retain all user permissions. A command may be allowed to use locked pricing while still checking that the account is active, holds object permission, and sees valid current state.

Never treat a cache entry as a retained snapshot when the business never granted such retention.

## 4. Recheck must match exact action, object, and candidate

A decision allowing read on PR-101 does not allow approving PR-101. A decision allowing edit on PR-101 does not allow editing PR-202. These distinctions must be preserved across UI, API, and worker layers.

A decision can be described alongside its basis:

```text
PolicyDecision
  subject_id
  tenant_id
  action
  object_id
  object_version
  reviewed_content_revision
  candidate_fingerprint
  effective_policy_revision
  relevant_authority_revisions
  evaluated_at
  outcome
  required_conditions
```

This is an illustrative data model, not a promise that recording all fields protects the decision automatically. Those versions and conditions must be verified or protected at the point of use.

### Check both pre-change and post-change states

Suppose a user only has permission to edit requests in department A. The payload modifies `department_id` to B. If recheck checks permission only on the pre-change record, the user could move data into an unauthorized scope. If it checks only the candidate in B, they could hijack a record from a source scope they lacked permission over.

Therefore, policy may simultaneously require:

- Permission on the current object and source scope.
- Permission to modify the requested fields.
- Permission to use the target scope and new references.
- Permission to perform the action and intended state transition.

The candidate must be built server-side from schema and allowed-field lists. Never use an entity already overwritten by payload as the sole basis for authorization.

### Allow outcomes may carry conditions

A policy may require step-up authentication, a second approver, or another control step. Never flatten the result to `allowed=true` and drop the conditions.

If final approval is requested while a mandatory approval tier is missing, do not transition to `APPROVED`. The system must remain in or transition to an appropriate pending state per state machine and inform the user of next actions within what they are allowed to know.

## 5. Recheck alone still has a TOCTOU window

Consider the following flow:

```text
T1: Load fresh policy and verify Mai is allowed to approve.
T2: Administrator revokes permission or publishes stricter policy, then commits.
T3: Mai's request writes APPROVED by ID, without protecting permission bases.
```

T1 is a genuine recheck, yet does not protect T1–T3. Place the recheck inside a protocol that holds or verifies validity up to the decision point.

```mermaid
flowchart TD
    A[Receive command from authenticated identity] --> B[Prepare and validate schema]
    B --> C[Open transaction and acquire needed protection]
    C --> D[Read effective permissions, object, and policy]
    D --> E[Build candidate and re-evaluate]
    E --> F{Allowed and conditions met?}
    F -->|No| G[Do not execute state transition]
    F -->|Yes| H[Conditional write and save evidence]
    H --> I[Commit data, success audit, and outbox]
```

### Protection protocol must cover exact dependencies

One option is using a guard—a record or coordination mechanism in which both the decision transaction and policy/permission-changing transactions must participate:

1. The action-executing flow acquires appropriate protection locks before reading protected facts.
2. Flows changing policy, membership, or permission scope acquire conflicting locks on the same scope.
3. Both hold protection until the transaction finishes.
4. Every relevant update path, including admin tools and workers, must follow the protocol.

A tenant-level guard may be simple but cause high contention. Systems may use narrower scopes if proven to cover all dependencies and maintain consistent lock ordering. Specific locking behavior must be verified against the database in use.

Object versioning and state conditions are still required to protect business data. A permission guard does not replace controls preventing someone else from editing the amount or canceling the request.

### Simply comparing policy version before commit is not enough

If the application reads `policyRevision`, sees it unchanged, and runs an independent UPDATE statement, policy can still change after the comparison. An atomic verification mechanism or corresponding conflict protocol is needed, not just two reads placed close together.

Similarly, adding a subquery reading revision inside the write statement does not prove policy-updating transactions are coordinated as desired. Understand the engine's actual guarantees and the full read–write protocol.

## 6. Policy revision, policy epoch, and effective time

Policy revision typically identifies a rule version. A policy epoch can mark that the set of permission facts in a scope has changed. Neither concept inherently covers every decision input.

For example:

```text
policy_revision = 18
authority_epoch = 42
object_version = 7
```

If membership changes without incrementing `authority_epoch`, an epoch-based cache can still return wrong results. If the object changes while only the permission epoch is checked, the same problem remains.

To use revisions or epochs for result reuse, specify:

- Which changes must force the token to change.
- Whether tokens are read and verified under a consistent protocol.
- Whether candidate, action, and context are properly bound to the decision key.
- Whether time-based conditions can expire without any record being updated.

### Latest version is not necessarily the effective version

A policy may be published to take effect tomorrow; an unapproved draft must never be used as current rules. Policy selection must rely on publication status, tenant scope, and effective timestamp per contract.

Locking policy rows prevents concurrent data mutations under the protocol, yet time keeps moving. Scheduled rules can become effective without a new transaction updating rows at that instant.

Therefore, choose an appropriate `decisionTime` after required waits, then select the policy effective at that instant. If policy mandates validity at another milestone such as external effect time, design protection for that milestone separately. Never label an early timestamp “valid at commit”.

### Ordering with permission revocation must be stated clearly

With a locking protocol, two orderings are acceptable:

- Revocation or policy update commits first: the subsequent command reads new facts and may be rejected.
- Business command acquires protection first: permission/policy update must wait; the command may finish under protected facts and the new change takes effect for subsequent commands.

That does not mean submitting a revocation immediately aborts every in-flight action. If blocking incomplete effects is required, a mechanism at the appropriate stage and an ordering contract with that action are needed.

## 7. Java example: re-evaluating before final approval

The following snippet illustrates architecture, not a standalone program. Abstractions for transaction, guard, repository, and policy belong to the application; they do not describe a specific framework's API.

The example uses a tenant-level guard to make the protocol easy to see. It assumes all changes to permission facts used by the example within the tenant participate in the guard. Systems with global account states or external permission sources must extend the protocol to those dependencies; a tenant lock alone does not protect independent sources.

```java
ApprovalResult finalApprove(AuthenticatedContext requestContext,
                            ApproveCommand command) {
    schema.requireValid(command);

    return tx.required(() -> {
        PolicyGuard guard = guards.lockTenantDecision(
            requestContext.verifiedTenantId());
        AuthContext auth = principals.loadCurrentInScope(requestContext, guard);

        PurchaseRequest current = requests.lockInTenant(
            auth.tenantId(), command.requestId())
            .orElseThrow(ResourceUnavailableException::new);
        RelatedFacts related = references.loadUnderDecisionProtocol(
            auth, current, guard);

        Instant decisionTime = decisionClock.nowAfterRequiredWaits();
        EffectivePolicy rules = policies.loadEffective(guard, decisionTime);
        revisions.requireReviewedContent(
            current.contentRevision(), command.reviewedContentRevision());
        ApprovalCandidate candidate = transitions.planFinalApproval(current);

        PolicyDecision decision = engine.evaluate(
            auth, Action.FINAL_APPROVE, current, candidate,
            related, rules, decisionTime);
        decision.requireAllowWithoutUnmetConditions();
        workflow.requireAllowedTransition(current, candidate);
        invariants.requireValidApproval(auth, current, candidate, related);

        int changed = requests.applyApprovalIfUnchanged(
            auth.tenantId(), current.id(), current.metadataVersion(),
            current.contentRevision(), current.status(), candidate);
        if (changed != 1) {
            throw new ApprovalConflictException();
        }

        ApprovalRecord record = approvals.insert(
            auth, current, candidate, rules.revision(), decisionTime);
        audit.recordApprovalDecision(record, decision);
        outbox.appendApprovalCommitted(record.id());
        return ApprovalResult.accepted(record.id());
    });
}
```

### Mandatory contract of the example

- Identity and tenant in `requestContext` are authenticated and verified at entry. Specific execution permissions are still reloaded inside the decision protocol.
- Transactions changing policies or permission facts must acquire a conflicting lock with `lockTenantDecision`; no admin path may write directly bypassing the guard.
- `loadCurrentInScope` does not merely read old roles from a token and relabel them as current permissions.
- `loadUnderDecisionProtocol` reads and protects required references, or uses bound immutable versions. An arbitrary read outside the protocol is insufficient.
- Candidate is built from authoritative data and supported actions, without arbitrary client-forced target states.
- Policy is selected by the defined effective milestone. Every condition attached to an allow outcome must be enforced.
- `applyApprovalIfUnchanged` checks tenant, object, version, revision, and source state; a row count other than 1 must not be treated as success.
- Changes to line items or supporting documents must update the revision or participate in corresponding content-protection mechanisms. Locking the parent row does not automatically cover every child write path.
- State change, approval record, success audit, and outbox commit or roll back together. Never emit success notifications before commit.

`decisionTime` in the example is the protected evaluation point, not when an external service processes the event. If the transaction rolls back, there is no successful approval simply because `engine.evaluate()` returned allow.

## 8. When the recheck result differs from before

The system must handle differences according to business semantics rather than forcing requests to succeed at all costs.

| New outcome | Appropriate handling |
|---|---|
| No longer authorized | Do not apply action; return error within scope of permitted disclosure |
| Content no longer matches reviewed revision | Report conflict and require viewing/confirming new content |
| Additional approval tier or step-up auth needed | Go through mandatory step; do not jump straight to final state |
| Source state changed | Handle per state machine or return conflict |
| Expired or insufficient resources | Do not use preview result to bypass current conditions |
| Cannot retrieve trusted policy facts | Block sensitive action, controlled retry, or transition to pending verification |

Inability to retrieve policy means insufficient basis to allow, yet does not necessarily mean the user is permanently forbidden. Distinguish indeterminate or infrastructure errors from true business denials to avoid misrecording them as final business rejections.

### Do not legitimize new content with old confirmation

If the request rises from 80 to 150 million, a new policy might still let Mai approve 150 million. That does not prove Mai reviewed and agreed to the 150 million content. Permission recheck and checking the user-confirmed revision solve two distinct requirements.

Similarly, policy relaxation does not turn a failed command into a newly executed command. Retry semantics and receipt states must follow the endpoint contract.

### Do not silently undo committed decisions

New policies typically apply to decisions within their effective scope. If completed approvals need re-examination, a separate workflow with explicit permissions, states, and history is required. Rechecking on a new request is not an operation to silently rewrite the past.

## 9. Workers, retries, and idempotency

A background job should store server-bound actor, tenant, action, object, and payload or revision. The worker must know on whose behalf it acts and which intent it executes.

### When the job begins execution

- Read authoritative job and object state.
- Evaluate current required permissions and policy at the commit unit.
- Verify the content or revision the user confirmed.
- Never use the worker's administrative privileges to bypass the requester's business permissions.
- If step-up authentication is required that the job cannot satisfy, route to an appropriate workflow; never treat service privileges as a substitute.

An `authorized=true` result saved at enqueue time does not live indefinitely across hours. If a job is genuinely authorized to use a retained decision, store the basis and retention scope rather than a contextless boolean.

### When retrying an uncommitted attempt

Roll back the failed attempt and reopen the transaction unit under the mechanism in use. Re-read and re-evaluate mutable facts. Never carry over a candidate tagged `allowed=true` from a prior transaction and just rerun the UPDATE.

Retries must not silently replace `reviewedContentRevision` with the latest version or drop policy conditions just to avoid conflicts. User intent and confirmation requirements must still be upheld.

### When the command committed but the response was lost

This is an idempotent read of an old outcome, not a request to re-execute the action. Return the committed receipt after verifying current view permission, without trying to approve again on the new state.

Same key with different payload must be detected. Receipts must never expose data belonging to another actor or tenant. If an endpoint persists denials as final outcomes for a key, behavior on resend after policy changes must be defined clearly instead of arbitrarily changing the key's meaning.

## 10. Caching, external policy engines, and decision evidence

### Caching rules differs from caching allow outcomes

A compiled immutable policy version can be cached by tenant and revision. Still, you must select the exact currently applicable revision and apply matching facts at the decision point.

Caching `canApprove(user, request)` results is harder because outcomes may depend on action, candidate, content, permissions, policy, references, and time. Cache keys missing any dependency can return decisions from another context.

Short TTLs or invalidation events reduce staleness, but do not create atomic revocation guarantees. If using epochs, every relevant change must update the epoch under protocol; if using bounded delay, disclose it as an accepted latency bound.

### Batch evaluation vs. per-object decisions

An import may load policies and facts in batch, then evaluate each candidate. One allowed object does not grant permission to other rows. File-wide preview results do not replace rechecks at each commit unit when policies or data may change.

Preparing schemas and parsing before the transaction helps shorten lock hold times. Never shorten lock hold times by moving authorization decisions outside the protocol and using those results as if still protected.

### When the decision engine is another service

A policy decision service may return a revision, outcome, and attached conditions. A just-returned call does not prove the service's policy did not change before the application writes.

If the external service does not join a shared protection protocol, the application needs another contract meeting requirements: such as a decision bound and retained within a defined scope, an accepted snapshot, or verification at the effect-producing site. Never claim instant revocation merely because you called that service twice.

Signed evidence must bind subject, tenant, action, object, content or fingerprint, policy, and validity window. Signatures protect integrity; they do not handle revocation or object data mutations on their own.

When the decision service is unavailable, never fall back silently to a stale allow decision indefinitely. Choose to deny execution, wait, or retry per business requirements and defined assurance levels.

## 11. Audits must connect decisions to their bases

Useful audits help answer: who acted, on which content, under which rules, and why the outcome was allowed or denied.

Fields to record may include:

- Subject, tenant, action, and relevant delegation info.
- Object, version, reviewed revision, and candidate fingerprint.
- Policy revision, relevant authority revisions, and evaluation timestamp.
- Outcome with reason codes, extra conditions, or indeterminate errors.
- Request/job ID, idempotency correlation key, and decision identifier.
- Transaction outcome or link to the committed business record.

Never label a decision “approved” simply because policy returned allow when the transaction has not committed. Success audits can reside in the data transaction; denial or rollback trails need an appropriate write path so they do not vanish with failed transactions.

Never log tokens, secrets, full supporting documents, or unnecessary personal data. Internal reason codes need not be returned verbatim to callers lacking view rights on the object.

Monitoring the rate of rechecks flipping from allow to deny, policy unavailability, revision conflicts, and blocked jobs helps uncover both design flaws and intentional race attempts.

## 12. Testing policy recheck via controlled ordering

Tests must verify data changes, success audits, and side effects rather than merely proving a policy function was called twice. Use independent transactions or connections with explicit synchronization points.

### Policy changes before decision point

```text
1. Preview PR-101 worth 80 million under 100 million limit: allowed.
2. Have transaction B publish an effective policy lowering the limit to 50 million.
3. B commits under the same guard protocol.
4. Let A proceed into the approval decision point.

Expected:
  A uses the new effective policy and does not perform final approval.
  No APPROVED state or success events from the blocked command.
```

### Command acquires protection before policy change

```text
1. A acquires guard and reads currently effective facts.
2. B begins changing policy but must wait at the conflict point.
3. A completes transaction under current contract.
4. B resumes and commits new policy.
5. Subsequent new commands must use the new policy.
```

This scenario tests the chosen effective ordering. Do not place a barrier requiring both A and B to hold an exclusive lock simultaneously before proceeding; that schedule is impossible.

### Additional scenario matrix

| Scenario | Outcome to prove |
|---|---|
| Permission changes while object version stays unchanged | Recheck still detects fresh permission facts accurately |
| Object or candidate changes while policy revision stays unchanged | Does not reuse decision for different data |
| Request moves department or changes references | Checks full source scope, target scope, and related objects |
| New policy requires additional approval tier | Does not drop conditions to reach final state |
| Future policy published but not yet effective | Does not mistakenly use version merely because revision is higher |
| Effective time crosses boundary while waiting for lock | Selects exact policy for defined decision milestone |
| Job runs after actor loses permission | Does not use worker privilege to bypass policy |
| Policy engine unavailable | Does not reuse stale allow indefinitely or misrecord as business denial |
| Signed allow result for wrong action, object, or payload | Not applied to current command |
| Conflict triggers retry | Re-reads and re-evaluates; does not silently swap user-reviewed revision |
| Response lost after commit | Returns receipt per permission, does not re-execute action |
| Admin tool modifies permissions or policy | Joins the same protocol, creates no unguarded write path |

Useful properties for expanding tests:

- Every committed action has a decision basis bound to exact subject, tenant, action, and content.
- An old decision cannot be applied to another candidate or object.
- Additional policy conditions are enforced or the final action is not accepted.
- Every path altering critical dependencies conflicts or is detected under the chosen protocol.
- Replaying old outcomes creates no new business effect.

## 13. Design checklist

- Which policies and facts genuinely affect this command?
- At which boundary must conditions be current, and what is intentionally retained?
- Does recheck use the exact actor, tenant, action, object, and actual candidate?
- Is the selected policy the effective version or merely the latest in config storage?
- Does an allow outcome carry conditions, and where are those conditions enforced?
- Which mechanism protects facts between recheck and write?
- Are global permission updates, object relationships, and external policies covered within the guarantee scope?
- Do workers and retries re-evaluate while still preserving user intent?
- Are policy infrastructure failures distinguished from business denials?
- Do audits and tests connect results to basis versions and actually committed transactions?

Policy recheck is valuable when it yields a fresh decision on the exact bases, and that decision is kept valid or verified up to execution. Calling a check function again is only one step; protecting the link between policy, data, and action is what upholds business rules against TOCTOU.
