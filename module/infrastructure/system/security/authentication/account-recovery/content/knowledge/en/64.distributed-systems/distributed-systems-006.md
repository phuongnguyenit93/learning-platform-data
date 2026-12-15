# Partial failure handling in account recovery

## 1. Partial failure differs from a completely failed request

An account recovery workflow may coordinate identity verification, risk evaluation, approvals, credential management, session management, and notification delivery. One component can succeed while another has not yet processed, lost connectivity, or failed to respond.

**Partial failure** is a situation where only part of the workflow's steps or effects reach the desired outcome. **Partial failure handling** is identifying the actual state, bounding risk, and continuing or terminating the workflow without creating unauthorized additional changes.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, partial failures can directly impact passwords, MFA, passkeys, single-use tokens, and login sessions. Therefore, the system cannot simply catch an exception and retry the entire flow.

### Opening example

A user loses their MFA device. The identity service records the authentication factor change, but the response back to the coordinator is lost. At the same time, the session service has not confirmed handling old sessions and the email service is down.

Three facts must be kept separate:

- The MFA change may have committed.
- Session handling conditions may still be pending.
- An undelivered notification does not prove the MFA change failed.

If the coordinator marks everything as failed and reopens the token, it may permit execution a second time. If it marks complete immediately, it may conceal an unmet security condition.

## 2. Classify failures by what is known about the effect

A network error or technical response code does not always tell the business impact. At minimum, distinguish the following groups:

| Group | What is known | Handling direction |
|---|---|---|
| Effect not yet started | Basis exists that the command was not accepted or step has not run | May retry if grant and expiration remain valid |
| Confirmed failure with no effect | Executing source confirms transaction aborted or action did not run | Keep outcome and determine whether retry is allowed |
| Effect committed | Authoritative source recorded success | Do not repeat action; handle remaining missing steps |
| Outcome unknown | Unknown whether the effect occurred or not | Look up or reconcile before deciding to execute further |
| Partial success | Some steps committed while others are pending or errored | Continue with coordination or compensate step by step |

Timeouts generally fall into the unknown-outcome group from the caller's perspective. The receiving service may have finished and failed to send the response. Do not equate timeout with "no effect."

Authentication errors, evidence failing policy, and an unresponsive verification service are also distinct. One cannot conclude a user is fraudulent just because a verification provider is temporarily down; at the same time, that outage does not supply the verification result needed to issue a grant.

## 3. Define safety conditions before choosing recovery actions

Handling strategy must rely on the invariants of the recovery action:

1. Only the right tenant, account, request, and version may be affected.
2. A single-use grant must not execute additionally due to retries or lost responses.
3. No new authority is granted when required verification, risk, or approval conditions are missing.
4. Revoked or replaced credentials do not become valid again via rollback.
5. Affected sessions and grants are handled per policy before announcing the corresponding completion level.
6. Unknown states are represented truthfully, not converted into success or failure by guesswork.

When a condition required for a sensitive action cannot be verified, the request may need to be held or further steps restricted. This does not mean halting all functionality for all accounts.

Restrictions should follow risk scope: MFA re-enrollment operations, contested accounts, or affected session sets. A single email delivery failure should not turn into a system-wide lockout.

If a degraded processing mode exists, its conditions must be pre-defined by policy. Do not invent an MFA or evidence bypass just because the system needs quick recovery.

## 4. Model step-level results and overall workflow state

A single `failed` flag is insufficient for distributed flows. Store state per step, operation identifiers, and reconcilable results.

```text
recoveryOperationId
tenantId
accountId
recoveryRequestId
requestVersion
action
authorizationReference
workflowState
steps[]:
    stepId
    ownerService
    state
    externalOperationReference
    attemptCount
    lastObservedAt
    lastErrorCode
```

Possible step states may include:

```text
NOT_STARTED
IN_PROGRESS
SUCCEEDED
FAILED_NO_EFFECT
OUTCOME_UNKNOWN
COMPENSATION_PENDING
REQUIRES_INTERVENTION
```

This is an illustrative state set, not a sequence every step must traverse. `FAILED_NO_EFFECT` may only be used when properly substantiated; do not set this state solely from a client-side timeout.

Overall workflow state can aggregate from steps while preserving business meaning. For example:

| Observed outcome | Appropriate description |
|---|---|
| Credential not changed, waiting for verification result | Waiting for input conditions |
| Unknown whether identity service committed | Reconciling execution result |
| Credential changed, mandatory session condition remaining | Completing security steps |
| Security conditions met, email still pending | Action complete; notification processing if policy permits |
| Unable to automatically resolve an inconsistency | Requires authoritative intervention |

Do not let a notification failure overwrite a successful credential result. Also do not use overall workflow state to hide a pending security step.

## 5. Separate mandatory security steps from deferrable tasks

Each step's dependency level must be defined by action and policy.

| Step | Possible role | When failing, consider |
|---|---|---|
| Identity verification | Prerequisite for grant issuance | Not considered met without an accepted result |
| Risk evaluation | Condition for sensitive action | Hold pending or use explicitly approved degraded branch |
| Grant consumption and credential change | Primary security effect | Requires durable outcome and single-use enforcement |
| Session handling | May be mandatory prerequisite before opening access | Confirm invalidation mechanism or keep appropriate restrictions |
| Notification delivery | Can be decoupled from action commit | Retry separately; do not revert credential |
| Dashboard update | Observation projection | Can resynchronize from authoritative source |

Do not assume every email is secondary. If an email challenge is a verification condition or notification is an explicit prerequisite of execution policy, a failure at that step must be handled per that role.

Similarly, an analytics system or dashboard updating slowly does not necessarily have to block an action if it is not a decision source. Identify dependencies accurately to both maintain safety and avoid unnecessary disruption.

## 6. Reduce gaps with appropriate transaction boundaries

Within the same data domain, changes that must not be separated should be coordinated. For example, the credential-owning service can commit together:

```text
Consume execution grant
    + change credential within scope
    + store operation result
    + update security version if applicable
    + write outbox event
    → commit
```

If this transaction fails and the source confirms rollback, changes inside the transaction must not be treated as committed. If the transaction committed but the response was lost, the operation still permits looking up the result.

Components in other databases or services are not automatically inside that transaction. Outbox helps emit events from saved state, but does not automatically guarantee the session service or notification provider finished executing.

If grants and credentials are managed in two services, a clear authorization and execution contract is needed. Two sequential calls are not inherently atomic. It must be clear when the grant is locked in, how concurrent revocation is handled, and how results are found when responses are lost.

Checking remotely and writing elsewhere can leave a state-change window. If policy forbids executing after revocation at the decision point, the coordination mechanism must genuinely satisfy that requirement instead of relying solely on having just read `approved = true`.

## 7. Process for handling a partial failure

A practical sequence may include:

### Step 1: Record the failure and preserve identifiers

Keep the operation ID, step ID, tenant, account, and request version. Retries must not create a new business intent just to bypass an error state.

Do not write passwords, OTPs, or raw tokens into error reports. Reconciliation data needs to be sufficient to locate the operation without creating extra copies of secrets.

### Step 2: Determine what is known and what is unknown

Look up the result at the service owning the effect, not just by reading coordinator state. Without basis, keep `OUTCOME_UNKNOWN` on the observer side rather than guessing.

### Step 3: Apply temporary restrictions when necessary

Prevent steps that could escalate access or create extra credentials while state is unclear. If account access needs restriction, enforcement must exist at actual access points; flipping a state field ignored by every consumer creates no safety boundary.

### Step 4: Choose continuation per step

One can retry a step with no effect, continue subsequent steps of a committed action, compensate a temporary resource, or escalate to authoritative intervention. Do not apply one "on error, restart from the beginning" rule to every type of effect.

### Step 5: Verify current conditions

Before a new action, check expiration, version, scope, and revocation status per contract. Reconciling an old result and executing a new action have different requirements.

### Step 6: Record results and report the accurate completion level

Store the basis for continuing or stopping, step-level outcomes, and remaining pending conditions. User feedback must match actual state, avoiding making them think the credential did not change if it already did.

## 8. Controlled retries and single-use enforcement

Retries are appropriate when errors are recoverable and the target service has a supporting contract. Keep the same command or step identifier, authorized content, and scope.

An illustrative flow:

```text
Receive error or timeout
    → look up operation by original identifier
    → if succeeded: accept state, do not execute further
    → if confirmed no effect: consider valid retry
    → if unknown: continue reconciliation or escalate
```

Backoff, jitter, and concurrency limits help prevent overloading a failing service. These limits serve operations; they do not replace recovery grant checks.

A used grant must not be reset to unused for convenient retrying. If two commands with different keys reference the same grant, single-use enforcement must still block the second action.

Exhausting automatic retry windows does not prove a failed command had no effect. Unknown state must still be retained and coordinated for handling.

If the target service lacks deduplication and offers no result lookup, retrying a side effect can cause duplication. Change the integration approach or route such cases into an intervention workflow instead of promising once-only execution that the system cannot guarantee.

## 9. Compensation does not mean restoring every prior state

Some effects can be reversed or invalidated relatively cleanly, such as cancelling an unused temporary grant or deleting staging resources created by the operation. Other effects must not be mechanically reversed.

| Effect that occurred | Handling to consider | Danger |
|---|---|---|
| Password changed | Complete session policy, verify basis, or open incident flow | Automatically restoring old password because email failed |
| Sessions revoked | Keep revoked and allow fresh login under conditions | Reactivating old sessions to match prior state |
| Grant used | Preserve consumption history, reconcile operation | Reopening grant due to lost response |
| New factor determined invalid | Invalidate per policy, re-verify when needed | Deleting change history as if never executed |
| Notification sent | Send correction if needed and restrict link privileges | Assuming every email copy can be recalled |
| Unused temporary resource | Revoke or clean up per traced plan | Deleting by overly broad criteria affecting other operations |

In many cases, the safe path is moving forward to a newly verified state rather than rewinding. For instance, if the credential changed and session handling is pending, continue completing session handling rather than reverting to the old credential.

If the requester is suspected to be an attacker, do not continue issuing privileges just to finish the workflow. Transition to an appropriate security branch, preserve evidence, and control any privileges already generated.

## 10. Cancellation, expiration, and concurrent failures

A job may wait long enough for approval or the grant to expire. Having been created within the deadline does not automatically allow execution after expiration. The authoritative service must check time at the decision point per defined semantics.

If the result already committed beforehand, returning operation status is observing an old action, not re-executing after expiration. The lookup path still needs appropriate authorization and data limits.

Request cancellation can compete with execution:

```text
Branch A: cancellation accepted before decision point
    → new action is not executed

Branch B: action committed before cancellation took effect
    → preserve committed fact
    → evaluate revocation or follow-up handling if needed
```

The system must have an arbitration mechanism in the authoritative domain, not rely on event arrival order at a dashboard. A late cancellation message cannot automatically undo a committed credential change.

Worker leases are also another deadline. An old worker may still run after its lease expires; ownership versioning or an equivalent mechanism at the executing party is needed to block no-longer-valid stale commands.

## 11. Login sessions are part of security failure handling

Credential changes and session control must be coordinated per policy. If old tokens or sessions remain acceptable after a change, reporting completion too early can mislead about the protection achieved.

Establish clear basis for session handling status:

- Which revocation state did the session-owning service commit?
- How do access points check the state source or a security version?
- How stale can caches be under the accepted contract?
- Do sensitive actions require fresher checks?

A broker ACK does not prove sessions are blocked. An emitted event also does not prove every service applied it. If policy mandates immediate blocking, an enforcement path meeting that requirement must exist, or appropriate restrictions must remain in place.

If the session step cannot confirm immediately, the system can hold a security-completing state and continue retrying with identifiers. Do not automatically open a full session for the requester to "compensate" for an old-session handling failure.

Temporary restrictions must have clear scope, accountable owners, and release criteria. Do not leave an account stuck in a lockout nobody knows how to resolve simply because a background step exhausted retries.

## 12. Error queues, reconciliation, and manual intervention

Long-failing commands can be moved to a holding area or error queue. The purpose is to preserve investigation and continued coordination, not to create an unrestricted replay path.

Before replaying, verify:

1. Does the operation still match the tenant, account, and version?
2. Does the target service already have a result?
3. Is the authority for an unexecuted action still valid?
4. Do the payload or errors contain sensitive data needing protection?
5. Is the person or replay tool authorized for this scope?

Replay preserves business identifiers and the idempotency contract. Do not edit deadlines, tenants, or grant status just to make an old command run. If a new action is needed, it must have a new decision and grant per policy.

A reconciliation task can find stuck operations, query sources, and update observed state. It must not fabricate a verification or approval result just to make tables match.

Manual intervention must also be recorded by person and action. "Fixed manually" is insufficient to explain an account being reopened or an authentication factor changed.

## 13. Example handling a partially failed MFA recovery

Suppose operation `operation-demo-19` is authorized to re-enroll MFA and policy requires handling affected sessions before announcing completion.

| Milestone | Event | State to maintain |
|---|---|---|
| T1 | Identity service receives properly scoped command | Executing |
| T2 | Credential, grant consumption, operation, and outbox commit together | Primary action succeeded at source |
| T3 | Response back to coordinator is lost | Coordinator has unknown outcome; must not reopen grant |
| T4 | Session service is temporarily unable to process | Security conditions still pending completion |
| T5 | Coordinator looks up the same operation | Receives committed result; does not change MFA again |
| T6 | Session step retried with the same identifier | Reconciles or executes missing portion |
| T7 | Basis obtained that session policy was applied | Security completion conditions can be satisfied |
| T8 | Email still waiting to send | Track notification status separately if policy permits |

If at T6 a forged-evidence alert appears, do not simply continue the old plan. The system must evaluate the new state and apply an incident handling branch, such as invalidating related factors or grants per policy.

If the session step cannot yet be confirmed, the incomplete state must remain visible. The primary operation committing establishes the fact, but does not make all security dependencies succeed.

## 14. User feedback and observability

Users need to understand whether they should wait, sign in again, or perform a new verification step. A generic "error, please try again" response for every case can cause them to create multiple requests or alter content while the old operation already committed.

Appropriate feedback can state that the request is confirming outcomes or completing security steps, while providing an authorized status-check mechanism. Internal topology or fraud-detection data need not be exposed to unverified callers.

The operation lookup endpoint must enforce controls on caller, tenant, account, and returned data level. Knowing an operation ID does not automatically authorize viewing the recovery case or receiving a secret again.

Useful metrics include:

- Count of operations with unknown outcomes and their age.
- Count of cases where credential committed while session conditions remain pending.
- Outbox lag, redeliveries, and reconciliation errors.
- Commands replayed after grant expiration or version change.
- Failed compensation steps and cases requiring intervention.

Logs should link request, operation, step, attempt, and outcome source, without containing raw tokens, passwords, or recovery codes. Closing an alert must have a resolution basis, not just a status label change.

## 15. Design scenarios to clarify

The following scenarios describe desired behavior, not reports of executed system tests:

| Scenario | Appropriate behavior |
|---|---|
| Verification service unresponsive | Keep no-result state; do not infer verification succeeded |
| Credential change commits but response lost | Look up operation; do not execute again |
| Primary transaction confirmed rolled back | Do not announce committed effect; retry only if grant remains valid |
| Session service has not confirmed mandatory condition | Keep pending state and necessary restrictions |
| Email fails after credential already changed | Retry notification separately; do not restore old credential |
| Grant expires while job waits | Do not use job creation time to bypass execution deadline |
| Cancellation arrives after action committed | Preserve history and handle revocation or follow-up per policy |
| Old worker continues after losing lease | Executing party blocks no-longer-valid command |
| Error queue manually replayed | Check permissions, source result, and version before running |
| Insufficient basis to determine external effect | Keep unknown state; do not mark as no effect |
| Forgery alert after partial success | Transition to new security handling; do not complete mechanically |

Core mistakes are treating timeouts as guaranteed rollbacks, retrying the entire flow with a new key, reopening used grants, and marking complete while security conditions remain missing.

Safe partial failure handling requires preserving committed facts, explicitly identifying unknowns, and choosing next actions effect by effect. A password, MFA, or passkey recovery flow must continue advancing toward an explainable safe state rather than merely trying to make every service display the same success label.
