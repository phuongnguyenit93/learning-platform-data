# Emergency action authority

In the **Emergency Actions** chapter of the **Business Logic Security** module, this lesson explains who is permitted to perform an emergency action, on which objects, during which time window, and under what conditions. The focus is on protecting business rules when the system must react rapidly to an incident.

An operation can be technically valid yet invalid in authority: an on-call operations account can call the payout pause API, yet mistakenly pauses all customers instead of a single unit experiencing an incident. Similarly, attaching an “emergency” label to a request does not make modifying prices, bypassing approval, or issuing refunds valid.

## 1. Learning objectives

After this lesson, learners can:

- Distinguish normal operational permissions, predefined emergency response permissions, and temporarily activated emergency grants.
- Model an emergency authority grant using subject, action, target objects, limits, time window, and approval evidence.
- Place business invariants into the grant, execution, revocation, and post-execution review flows.
- Prevent premature authorization checks, queue abuse, object-level privilege escalation, and duplicate execution.
- Design test scenarios demonstrating that emergency authority does not become a bypass for taking over administrative privileges.

## 2. Emergency action does not mean unlimited authority

An **emergency action** is an operation designed to limit damage or restore service when an incident occurs. **Emergency action authority** is the valid authority to decide and execute that operation, together with its bounding conditions.

**Break-glass** is a special access mechanism used when normal operational paths cannot meet response needs. This mechanism may waive a normal step under a predefined policy, but it must replace it with explicit emergency controls. It does not implicitly waive authentication, scope checks, evidence recording, or non-negotiable invariants.

Examples in a hypothetical payment platform:

| Action | Response purpose | Business logic risk |
| --- | --- | --- |
| Pause payouts for one unit | Stop money flow when account takeover is suspected | Pausing the wrong unit or holding funds past the allowed window |
| Lock payout destination bank account changes | Prevent unauthorized payout destination changes | Locking the wrong customer or locking the entire system |
| Stop a promotional campaign | Block abuse of discount conditions | Rewriting prices of confirmed orders or legitimizing fraudulent orders |
| Route payouts to manual review | Slow down financial loss | Responder also self-approving their own transactions |
| Resume payouts after remediation | Restore service | Reopening while the root cause of the incident still exists |

Pausing, resuming, changing limits, and transferring funds are different actions. Do not grant a single broad `EMERGENCY_ADMIN` permission and let every processing branch trust that permission.

## 3. Separate three questions: who may request, who may approve, who may execute

An incident often involves multiple participants. Being the on-call engineer, incident commander, or infrastructure administrator does not automatically grant authority to modify all business data.

| Role | Responsibility that may be assigned | Limits to express in policy |
| --- | --- | --- |
| Detector | Report the incident, propose objects to isolate | Does not gain execution authority merely by creating an incident |
| Requester | Describe the action, scope, and reason | Cannot alter scope after approval while keeping the old grant |
| Approver | Approve a specific proposal | Must hold sufficient authority for that exact scope; cannot self-approve when policy forbids it |
| Executor | Submit commands within granted bounds | Cannot transfer the grant to another account |
| Execution service | Verify conditions and mutate state | Must not use a service account's privileges to bypass the initiator's authorization |
| Post-execution reviewer | Reconcile decisions against actual impact | Must not edit or delete approval history to clean up records |

**Separation of duties** must be checked using stable identifiers and appropriate authority relationships, not merely by comparing display names. For high-risk actions, two accounts controlled by the same person do not constitute two independent approvers.

Not every emergency operation must wait for two people. A policy may allow a registered on-call responder to temporarily lock one feature of exactly one unit for a short duration, then require post-execution review. This permission must be designed in advance, with clear limits and immediate alerting; it is not an exception self-declared by the caller.

## 4. Define invariants before designing the API

An invariant is a condition that must always hold whether the request arrives via the admin UI, an internal API, a background job, or a CLI tool. For emergency actions, distinguish three groups:

1. **Normal conditions that may be substituted:** for example, replacing a scheduled approval meeting with an emergency workflow involving designated on-call personnel.
2. **Mandatory emergency conditions:** for example, step-up authentication, incident linkage, and scope limits.
3. **Invariants that must not be broken:** for example, no cross-unit access, no rewriting transaction history as if it never happened, and never executing a money transfer twice.

Illustrative invariants:

- Every command is tied to an authenticated subject and a valid incident.
- A granted permission is used only for the approved action, unit, and target objects.
- A requester cannot self-approve an action for which policy requires an independent person.
- A grant is not effective before its start time or from its expiration time onward.
- A revoked grant cannot be used to initiate further changes after the revocation becomes effective.
- A business command produces its effect only once, even if the client retries after losing connectivity.
- Permission to temporarily lock does not imply permission to unlock, adjust balances, or change payout recipients.
- Every committed business change must have a corresponding durably stored audit record.

The conditions for a new execution can be expressed as follows:

```text
canExecute(subject, command, grant, target, now) =
    authenticated(subject)
    AND authenticationMeetsPolicy(subject)
    AND subject.id == grant.executorId
    AND grant.status == ACTIVE
    AND grant.validFrom <= now < grant.expiresAt
    AND incidentAllowsAction(grant.incidentId, command.action)
    AND command.tenantId == grant.tenantId == target.tenantId
    AND command.action is in grant.allowedActions
    AND target.id is in grant.targetScope
    AND command.parameters satisfy grant.limits
    AND approvalIsValidForCurrentGrant(grant)
    AND transitionIsAllowed(target.state, command.action)
```

This is an illustrative condition set, not a verbatim expression for every system. Fields inside `command` are untrusted data until verified against the grant and target object retrieved from the server side.

## 5. Emergency authority matrix by action and impact

Policy should be based on actual impact, not merely endpoint names. The durations in the table below are illustrative examples for study, not mandatory standards.

| Action | Example scope | Example grant method | Business conditions |
| --- | --- | --- | --- |
| Pause payout bank account changes | One unit | Qualified on-call responder activates a predefined permission, valid for 15 minutes | Do not alter the current payout destination; emit alert |
| Pause payouts | One unit, max 30 minutes | One proposer and one independent approver | Record explicit reason; do not modify completed transactions |
| Wide-area payout pause | List of units or system-wide | Dedicated workflow with appropriately authorized approvers | Scope represented explicitly, with impact assessment |
| Resume payouts | Paused units | Separate resume permission | Verify recovery conditions; only clear blocking reasons within authority |
| Refund or adjustment entry | Specific transaction, amount limit | Predefined dedicated financial workflow | Keep ledger balanced, do not delete history, prevent duplicate execution |

A short-lived grant is still dangerous if it permits acting across all units. Conversely, a grant affecting only a single object is still dangerous if it allows an unlimited amount. Limits on targets, parameters, count, time, and allowed state transitions must be combined.

Policy must also account for **cumulative impact**. If each grant allows at most a capped amount but someone can request thousands of grants, per-grant limits alone will not prevent abuse. Cumulative quotas must be checked and updated atomically within the protected boundary.

## 6. Modeling an emergency authority grant

A grant record should be specific enough for the server to decide without inferring intent from free-text notes:

```yaml
# Illustrative data for an authority model, not a prebuilt module configuration.
grantId: eg-481
incidentId: inc-932
requesterId: user-a
executorId: user-a
tenantId: tenant-17
allowedActions:
  - PAYOUT_PAUSE
targetScope:
  payoutProfileIds:
    - profile-21
limits:
  maxPauseSeconds: 1800
validFrom: 2026-11-22T03:00:00Z
expiresAt: 2026-11-22T03:15:00Z
approval:
  approverId: user-b
  approvedAt: 2026-11-22T02:59:00Z
  approvedRequestVersion: 3
status: ACTIVE
version: 4
```

Key points:

- `executorId` binds the executor; knowing `grantId` does not mean being permitted to use the grant.
- `tenantId` and the object list prevent changing an ID in the URL to affect another scope.
- `allowedActions` must not use wildcards unless there is a dedicated policy for that scope.
- `approvedRequestVersion` binds the approval to the exact proposal content. Changing the executor, target, action, limits, or duration must invalidate the old approval or create a new proposal.
- `version` supports concurrency control and tracking changes to the grant.
- `expiresAt` is the deadline for using the grant under the execution policy; it does not by itself define when the system unlocks the target again.

**Authority lifetime** must be separated from **effect lifetime**. A grant might be usable for only 15 minutes, while a validly executed command can create a pause state lasting 30 minutes. A pause state may also be held until a separate resume command is issued. Automatic reopening upon expiration is appropriate only if business policy has evaluated and accepted that behavior.

A signed token can carry identifiers or part of the grant conditions, but a signature does not prove the grant has not been revoked. If revocation must take effect immediately for new commands, the server must check the current state from a source with appropriate consistency or use an equivalent verification mechanism. Never let a non-expired JWT become immutable emergency authority for its entire lifetime.

## 7. Grant state machine and business state machine

The two state machines are related but must not be merged into one.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: Valid approval and activation
    REQUESTED --> REJECTED: Rejected
    REQUESTED --> CANCELLED: Proposal cancelled
    REQUESTED --> EXPIRED: Expired
    ACTIVE --> EXPIRED: Expired
    ACTIVE --> REVOKED: Revoked
    ACTIVE --> EXHAUSTED: Quota exhausted if applicable
```

The state stored in the database might not yet have been transitioned to `EXPIRED` by a background job at the exact boundary. Therefore, every execution must still compare the current time against `expiresAt`; never read only `status == ACTIVE`.

For a payout profile, the business state machine might be:

```mermaid
stateDiagram-v2
    [*] --> ENABLED
    ENABLED --> PAUSED: PAYOUT_PAUSE permitted
    PAUSED --> ENABLED: PAYOUT_RESUME and recovery conditions met
```

In practice, a profile can be blocked by multiple reasons simultaneously: a security incident, a dispute, a compliance check, or an operational action. In that case, a single `paused` boolean flag is insufficient. Independent hold records can be stored, allowing payouts only when no active hold records remain.

For example, the response team's permission allows removing the hold record created for incident `inc-932`, but must not delete a hold record belonging to another process. The “resume” command must specify which record is being cleared, rather than setting `paused = false` and inadvertently wiping out all safeguards.

## 8. Checking authority at the point of effect

### 8.1. Do not trust emergency flags and authority data sent by the client

The following code creates a dangerous bypass:

```java
// Bad example: the client chooses to skip checks.
if (request.emergency()) {
    payoutService.pause(request.profileId());
    return;
}
checkNormalPermission(currentUser, request.profileId());
```

Similarly, `X-Emergency: true`, `approvedBy`, `role=incident-admin`, or a `tenantId` in the request body cannot prove authority on their own. The server must obtain the subject from the authentication context and retrieve approval decisions from a trusted data store.

Nor should there be a `catch` branch along the lines of “if the authorization service errors, let the admin proceed”. The emergency path policy must exist independently, be explicitly identified, and have its own limits and evidence.

### 8.2. Authority valid at intake can be invalid at processing time

A common flawed flow:

1. The API checks permission and enqueues the command.
2. The grant is revoked or expires.
3. A worker picks up the command, uses a privileged service account, and executes without re-checking.

A worker's privileges do not substitute for the initiator's authority. Messages must carry the initiator identifier, grant, incident, command, and necessary parameters over an integrity-controlled channel. The worker must reload the grant and target object state before producing an effect.

For long-running broad tasks, it must be clearly defined whether the authorized unit is the entire campaign or each work item. If revocation must stop items that have not started, each item must be re-checked before its commit point. Do not let an approval of an initial job endlessly legitimize follow-on items spawned afterward.

### 8.3. Synchronize authority checks with business updates

The Java-style pseudocode below illustrates a pause command within **a single database**. This is a design structure; functions must be implemented and verified according to the transaction, locking, and time semantics of the actual DBMS.

```java
PauseResult pausePayout(AuthenticatedActor actor, PauseCommand cmd) {
    requireTrustedIdentity(actor);
    requireRecentStepUpIfPolicyRequires(actor);

    return transaction.run(() -> {
        // Command receipts use a unique key on actor + tenant + idempotencyKey.
        // Concurrent requests must be serialized on this receipt.
        Receipt receipt = receipts.lockOrCreate(
            actor.id(), cmd.tenantId(), cmd.idempotencyKey()
        );
        receipt.requireSameCanonicalPayload(cmd);

        if (receipt.isCompleted()) {
            // Only return the prior result if the caller is still authorized to view it.
            requireCanReadReceipt(actor, receipt);
            return receipt.savedResult();
        }

        // The revocation flow must also lock this exact grant record.
        EmergencyGrant grant = grants.lockForUpdate(cmd.grantId());
        PayoutProfile profile = profiles.lockForUpdate(cmd.profileId());
        Incident incident = incidents.lockForUpdate(grant.incidentId());

        // Read authoritative time after acquiring the required locks.
        Instant checkedAt = databaseClock.currentInstant();
        policy.requireAllowedPause(actor, cmd, grant, profile, incident, checkedAt);
        profile.requirePauseTransitionAllowed();

        // Record a specific blocking reason instead of overwriting all other blocking reasons.
        PayoutHold hold = profile.addIncidentHold(
            grant.incidentId(), cmd.requestedPauseSeconds(), checkedAt
        );
        grants.consumeBudgetIfLimited(grant, cmd);
        PauseResult result = PauseResult.from(hold);

        // Audit and outbox are committed together with the business change.
        audit.appendSuccess(actor, cmd, grant, profile, checkedAt);
        outbox.appendPayoutPaused(profile, hold, cmd.commandId());
        receipt.complete(result);
        return result;
    });
}
```

Conditions that make this structure meaningful:

- The policy function checks all of executor, action, unit, target object, time window, incident status, approval, and quota; not merely a role.
- All related update paths follow a consistent lock acquisition order to minimize deadlocks; if a deadlock or conflict occurs, retry under a bounded policy and re-check authority.
- Re-granting, scope edits, revocation, and incident closure must coordinate with the corresponding locks or versioning mechanisms. Locking one row does not protect policy data that can be mutated freely elsewhere.
- The command receipt has a real unique constraint in the database; checking existence with an ordinary query is insufficient against two concurrent requests.
- If writing the audit or outbox fails, the transaction must not commit the business change in this model.

Returning an already completed result is **re-reading a receipt**, not a new execution. Therefore, an expired emergency grant does not necessarily prevent reading the old result; permission to read the receipt must still be checked to prevent data leakage.

### 8.4. Explicitly define when revocation and expiration take effect

One cannot simply say “revoke immediately” while ignoring in-flight commands. In the locking model above:

- If the revocation transaction commits before the command acquires and checks the grant, the command must be rejected.
- If the command already holds the lock, passed validation, and continues the transaction, the revocation operation waits. That command may commit before revocation completes.
- Once revocation has completed, a new command under the same protocol must not use the old grant to create an effect.

The check under lock is the authority decision point in this example. The system may allow a short already-accepted transaction to finish slightly past `expiresAt`. If business requirements are stricter—such as rejecting operations after a specific hard cutoff—the cutoff and enforcement mechanism must be modeled at the point where the effect is applied; one cannot claim that a check at request entry guarantees a commit-time deadline.

In distributed systems, this database's locks do not automatically stop another service from continuing to process. A monotonically increasing grant version or fencing token checked atomically by the target service when applying the command may be needed. The target service must know which versions have been invalidated under a consistent protocol; merely adding a `version` field to a message does not solve revocation.

## 9. Preventing duplicate execution and quota bypass

Operators may click again if they do not see a response. Proxies may retry, queues may redeliver, and an abuser may intentionally send requests in parallel.

Idempotency design must answer four questions:

1. **What is the key's scope?** For example, a combination of initiator, unit, and `idempotencyKey`, matching the system's authorization model.
2. **What counts as the same command?** Comparing a canonical representation or fingerprint of the action, target object, incident, grant, and meaningful business parameters.
3. **What if the same key has different content?** Reject with conflict; never return an old result for a command whose target or pause duration was changed.
4. **How long is the result retained?** It must cover the retry window and redelivery risk. Once a receipt expires, invariants or business constraints must still prevent an old effect from being invalidly recreated.

Idempotency does not replace authorization. A command with a new key under an expired grant must still be rejected. Conversely, the same key and same payload already committed must only return the old result, without creating another hold, consuming quota again, or emitting another success event for the same effect.

If the grant limits execution count or monetary amount, checking and deducting the quota must sit inside the same atomic mechanism as the business change. Two transactions that both see “one use remaining” must not both succeed.

For external effects such as calling a payment gateway, do not hold a database transaction open and treat the HTTP call as part of an atomic commit. Persist the intent and outbox inside the transaction, dispatch the command with an idempotency key to the receiver, process confirmations, and reconcile state. It must be separately defined whether authority is checked at intent creation, at dispatch, or at the receiver, along with how revocation between those points is handled.

## 10. Emergency activation when control components fail

If the approval service itself or the identity provider fails, the system may need a fallback response path. This mechanism must be prepared before an incident occurs:

- Use fallback identities with accountable individuals and appropriate authentication methods; avoid shared accounts where the operator cannot be identified.
- Permit only a narrow set of response actions, such as pausing a specific function, with predefined scope and duration.
- Persist durable evidence directly at the execution path, then sync to the audit system upon recovery.
- Define procedures for notification, revocation, post-execution review, and returning to the normal operational path.
- Run drills to prove the fallback path still checks target objects, quotas, and deduplication.

“Fail-closed” means a decision lacking valid evidence does not automatically become allowed. It does not mean every action must depend on a single online service. An independent fallback path can be designed, but that path must still prove authority within its own scope.

If the minimum evidence required by policy cannot be stored, the system must not silently proceed and hope to backfill later. A response path permitted to log locally must have durable storage, appropriate tamper-resistance controls, and a predefined handoff procedure; in-memory-only logs do not satisfy this condition.

## 11. Auditing, alerting, and restoring normal authority

A success record should make it possible to answer:

- Who requested, who approved, who executed, and which service applied it?
- Which incident, grant version, and policy version did it belong to?
- Which action, unit, and target objects were affected?
- Which limits were checked, and what were the before and after states?
- When was authority checked, when was the result recorded, and which commands link the steps?
- How did the grant expire, get revoked, or exhaust its quota?

For denied requests, store structured reasons sufficient for investigation, without inadvertently leaking resources the caller is not authorized to know about. Do not write tokens, passwords, backup secrets, or unnecessary sensitive data into logs. Do not return internal policy details to every client simply because the system recorded details in audit.

Denial records need a separate recording path if the business transaction rolls back; if recorded in the same transaction that rolls back, the denial evidence is lost as well. Recording a denial decision must not turn the failure into a success result.

Alerting supervisors is a detective control; it does not replace blocking unauthorized commands. If guaranteed delivery of notifications is required, persist the notification event durably first and deliver via a retry mechanism. Monitor delivery latency and handle backlogs.

Post-execution review should reconcile actual actions against approved content, check remaining grants, pending commands, and business states still affected. Closing an incident may invalidate related grants per policy, but does not mean automatically reopening every paused function.

For irreversible changes, use separately approved compensating actions. For example, a transferred amount cannot be “undone” by deleting a history row. Reopening payouts also does not reverse transactions that already occurred earlier.

## 12. End-to-end scenario: bounded payout pause

Suppose there are signs of unauthorized payout bank account changes on `tenant-17`. On-call responder `user-a` proposes pausing `profile-21` for at most 30 minutes, linked to incident `inc-932`.

1. The server verifies `user-a` belongs to a group eligible to request this action and that the incident allows the corresponding response workflow.
2. `user-b`, who has authority over `tenant-17`, approves the exact proposal version. The system creates `eg-481`, allowing `user-a` to execute within 15 minutes.
3. `user-a` sends the command with `idempotencyKey = pause-inc-932-profile-21`. The API obtains the identity from the authenticated session, not from a self-declared `executorId` in the body.
4. The transaction locks the command receipt, grant, and target object under the defined protocol; checks scope, time window, approval, state, and the 30-minute limit.
5. The system creates a hold record linked to `inc-932`, writes audit and outbox, and commits.
6. The client loses connectivity and resends the same command. The system checks permission to view the receipt and returns the stored result without creating another pause.
7. If the same key is sent with `profile-99`, the system rejects because the command content differs. If a new key is used to affect `profile-99`, the grant is rejected as out of scope.
8. Expiration of grant `eg-481` does not automatically remove the hold record. After investigation, an actor with resume authority runs the separate workflow and removes only the record belonging to `inc-932` when conditions are met.

If a worker is waiting at step 4 and the grant is revoked before the effective check point, the command must fail. Having received an HTTP success earlier or having been placed on a queue is not evidence that the business effect was authorized and completed.

## 13. Testing authority abuse paths

Tests must observe both authorization decisions and post-execution state, quotas, receipts, and events. Checking only HTTP status codes misses cases where the API returned an error yet mutated the database.

| Scenario | Result to prove |
| --- | --- |
| Regular account sends `emergency=true` flag | No authority granted from the flag; business data unchanged |
| Executor changes `tenantId` or `profileId` | Blocked by object-level authorization and unit scope |
| Someone other than `executorId` uses a valid `grantId` | Execution denied despite knowing the grant identifier |
| Requester self-approves an action requiring an independent person | No effective grant is created |
| Scope changed or duration increased after approval | Old approval is no longer sufficient to execute the new content |
| Time equals `expiresAt` | New check is rejected under condition `now < expiresAt` |
| `status` is still `ACTIVE` but past expiration | Rejected even though background job has not updated status |
| Grant revoked while command is still in queue | Worker re-checks and creates no new effect |
| Revocation races with execution transaction | Result obeys the published serialization point, not cache read timing |
| Two requests with same key and same payload | Only one effect; replays return the same result if authorized to view |
| Same key but different payload | Rejected with conflict; new content not applied |
| Two commands with different keys race for the last use | Total effect does not exceed quota |
| Pause grant used to call resume | Rejected because it is a different action |
| Clearing one blocking reason when another remains | Profile remains blocked under the remaining active reason |
| Reading receipt as another user or unit | Does not leak the command result |
| Audit or outbox write fails in transaction | Business change does not commit under the chosen model |
| Authorization service unresponsive | Does not fail open; only predefined fallback path may operate |

For concurrency tests, use synchronization barriers or transaction control tools to produce the exact “check, revoke, commit” ordering. Do not merely add a sleep and treat failure to reproduce a race as proof of safety. For expiration tests, use a controllable clock and test before, at, and after expiration.

For queues and outbox, additionally test redelivery, out-of-order delivery if the architecture allows it, lost response after commit, and worker restarts. The result to prove is that invariants still hold when infrastructure retries, not only when the user clicks once.

## 14. Design decisions to finalize

A design can be considered concrete enough when it answers the following questions:

1. Who can request, who approves, and who executes each action?
2. Are any actions triggered immediately using predefined response permissions? What are their limits and post-execution review requirements?
3. Which objects, parameters, usage counts, and durations is a grant bound to?
4. Do changes to a proposal after approval invalidate the old grant?
5. Where is the authority decision point, and how are in-flight commands handled when a grant is revoked or expires?
6. Where do the API, worker, and target service re-check authority?
7. Which atomic constraints handle retries and concurrent commands?
8. How does grant expiration affect already created effects, and who has authority to restore normal operation?
9. Which evidence is stored in the same transaction, and which requires a separate durable mechanism?
10. If normal control paths fail, which fallback path is pre-authorized?

Emergency authority is protected by verifiable limits and provable state transitions. Every response path must preserve the ability to identify the accountable person, prevent out-of-scope effects, and explain accurately why a business change was permitted.
