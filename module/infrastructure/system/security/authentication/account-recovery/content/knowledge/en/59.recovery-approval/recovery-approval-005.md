# Approval expiration — Validity period for account recovery approvals

## 1. An approval is not an indefinitely valid permit

In an account recovery workflow, an authorized actor may approve invalidating a lost MFA factor, allowing passkey re-enrollment, or opening a password reset step. That approval is based on the evidence, risk level, party permissions, and plan presented at a specific point in time.

Those conditions can change. The requester might find their device, the account might be elevated in privilege, a piece of evidence might expire, or the system might detect account takeover activity. If an old approval remains usable days later without bound, it becomes a dormant access capability waiting to be exploited.

Approval expiration is the point in time after which an approval may no longer be used to authorize a new action. In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this mechanism bounds how long a decision assisting a user after losing a password, MFA, passkey, or authentication device can be used.

Expiration is only one condition. An unexpired approval may still be unusable because it was revoked, already consumed, tied to the wrong account or plan, or no longer compliant with current policy.

## 2. Distinguish the expiration types within a single case

A recovery case typically contains several objects with deadlines. They serve different purposes and should not share a single ambiguous `expiresAt` field.

| Expiration type | What is bounded | Consequence on expiration |
|---|---|---|
| Approval request decision deadline | Window for reviewers to respond to a pending request | No more decisions accepted for that request round |
| Granted approval usability window | Window in which a decision can authorize the approved action | No new execution permitted based on that decision |
| Evidence freshness | Window in which verification results remain sufficiently fresh per policy | Evidence must be re-evaluated or re-collected as needed |
| Recovery token or grant TTL | Window in which the principal may use the granted recovery capability | No new consumption steps accepted after the corresponding limit |
| Recovery session TTL | Window in which the restricted session remains active | Operations protected by the expired session cannot continue |
| Execution step timeout | Window to process or resume an already-authorized operation | Stop or route according to operation policy |

For example, an approval expiring at 10:15 does not by itself answer whether a token validly issued at 10:14 may be used at 10:16. The system must explicitly specify whether the approval only authorizes issuing the token or must remain valid through token consumption by the user.

If two expirations depend on each other, that relationship must live in explicit policy and calculation logic. Never leave one engineering team assuming "tokens have their own TTL" while another team assumes "when approval expires, the token dies too."

## 3. Modeling a time-bounded approval

An approval record should bind the decision to a sufficiently specific scope:

```text
approvalId: approval-418
caseId: recovery-205
approvalRound: 3
planRevision: 8
targetIdentityId: identity-482
credentialAuthorityId: tenant-A
approvedActions:
  - INVALIDATE_FACTOR: factor-19
  - ISSUE_MFA_ENROLLMENT_GRANT
evidenceRevision: 4
policyVersion: recovery-policy-12
approverIdentityId: reviewer-27
approvedAt: 2026-11-24T03:00:00Z
expiresAt: 2026-11-24T03:15:00Z
state: APPROVED
```

The timestamps and 15-minute window in the example are illustrative only. They are not default configurations for every system.

A decision can be used only when conditions such as the following hold simultaneously:

- Matching case, target account, and credential authority domain.
- Matching approval round, plan revision, and action set.
- Enough valid approvers under separation-of-duties rules.
- Unexpired, unrevoked, and unconsumed under the chosen model.
- Current evidence, risk, and permissions still satisfy execution requirements.

Never check only `state == APPROVED`. The database row may still hold `APPROVED` even after the expiration timestamp has passed and the cleanup job has not yet run.

## 4. Determining start and expiration timestamps

### 4.1. Never rely on the browser clock for authorization

Authoritative timestamps must come from server infrastructure designed for this decision, such as the database clock or a unified server time source on the execution path.

The browser may display a countdown to help operators, but has no authority to decide whether an approval is still valid. Changing a local machine clock, tampering with request payloads, or resubmitting a screenshot must never revive an approval.

Store timestamps as absolute instants and convert to local time zones for display. A string like "10:15" without date and time zone causes ambiguity when approvers and executors operate across regions.

### 4.2. Validity windows need crisp boundaries

A straightforward convention is a half-open interval:

```text
approvedAt <= authorization_check_time < expiresAt
```

At exact `expiresAt`, the decision is already expired. When adopting this convention, every service must apply the same comparison operator. If one place uses `<` and another uses `<=`, boundary behavior becomes inconsistent.

### 4.3. Expiration may be capped by multiple sources

Policy can compute expiration as the earliest among the limits that actually apply:

```text
expiresAt = min(
    approvedAt + policy_approval_duration,
    case_deadline_if_any,
    required_evidence_validity_limit,
    relevant_delegation_expiration
)
```

Identify clearly which limits apply to which actions. Never accidentally introduce a missing limit as an uncontrolled infinite value.

If the computed limit is not strictly after the approval time, the system must not issue an approval that looks usable. It must require refreshing the relevant conditions or report explicitly that no valid execution window remains.

### 4.4. Cooling-off delays and expiration are two separate axes

A workflow may require a waiting period before execution to give the account owner a chance to respond. In that case, both `notBefore` and `expiresAt` are needed if the design uses both bounds.

```text
notBefore <= authorization_check_time < expiresAt
```

If the waiting period extends past the approval expiration, the case has no execution window. Policy must be adjusted or a new approval requested; never bypass either control just to make the request go through.

## 5. Choosing durations based on risk and operability

Short durations reduce the window during which a stolen or forgotten decision can be used. However, if shorter than normal processing time, operators may repeatedly request re-approval or seek shortcuts. Policy must balance impact against operational reality.

Inputs worth weighing include:

| Input | Effect on expiration design |
|---|---|
| Target account privilege level | High impact usually requires tighter control windows and re-verification |
| Action type | Changing a recovery channel differs from opening a bounded re-enrollment step |
| Evidence freshness and reliability | Time-sensitive evidence may cap decision usability |
| Signs of compromise or abuse | May require halting, revoking, or investigating rather than merely shortening TTL |
| Queue latency and external dependencies | Must maintain observability to catch cases expiring repeatedly before processing |
| Notification mechanisms and waiting periods | Must provide a feasible window after mandatory steps finish |

Never treat a short TTL as a substitute for identity verification or authorization checks. An approval granted to the wrong person that lives for only a few minutes can still suffice to take over an account.

API callers should not choose arbitrary expirations. If the product allows requesting a duration, the server must cap it by policy and store the actual applied value.

## 6. Expiration, revocation, and invalidation due to plan changes

These three reasons must be distinguished so operators understand how to respond.

| State or reason | Cause | Can execution proceed with the old decision? |
|---|---|---|
| Expired | Reached or passed the final usable timestamp | No |
| Revoked | Active decision to cancel validity, e.g., signs of account takeover appeared | No |
| Superseded | New approval round or plan rendered the old decision inapplicable | No |
| Scope mismatch | Wrong account, factor, action, or authority domain | No |
| Consumed | Decision already bound to an execution under a one-time model | Cannot create a new execution from that decision |

Expiration is an upper bound, not a promise that the approval will remain usable until that time. If risk changes, the system may need to revoke it early per policy.

Material changes such as changing the target account, adding an email change action, changing the factor to invalidate, or elevating account privileges require re-evaluation. Never keep the same `approvalId` and mutate the underlying plan beneath it.

For changes to an approver's role, policy must define what must be re-checked at execution time. Never assume every past approval automatically stays valid or automatically becomes void in all cases. The execution service must enforce current rules and record the rationale for its decision.

## 7. Checking at execution authorization time

A common mistake is checking expiration only when opening the UI or clicking submit. The request may sit in a queue and get processed only after the approval has already expired.

The execution path must have a clear point where the decision is consumed to authorize the operation—the execution-grant commitment point. Expiration checks must bind to this point alongside plan, state, and one-time-use checks.

An illustrative processing sequence:

```text
Start transaction or version-controlled update mechanism
  Read and protect case, plan, and approval state
  Acquire authoritative timestamp after gaining update lock
  Verify approval is unexpired and matches version
  Verify evidence, scope, risk, and independent approvals
  Check whether an execution already exists for this request
  Bind approval to the exact execution and immutable action set
  Persist execution command and required events
Commit change
```

Do not check the clock before waiting on a long lock and then reuse the stale timestamp after acquiring the lock. Likewise, transaction mechanisms may provide timestamps with different semantics; choose a time source matching when the system commits authorization rather than assuming every time function reflects the current instant.

If two workers process the same approval simultaneously, both might observe it as unexpired. Time checks do not prevent double use. State or uniqueness constraints are required so only one execution is created under the chosen model.

## 8. Asynchronous execution and actions crossing expiration

You must define clearly what was authorized before expiration versus what was merely queued. The two designs below have different semantics.

### 8.1. Approval must remain valid when the worker starts granting capability

In this design, queuing a request does not consume the approval. The worker must re-evaluate before creating or permitting the actual action.

If processing starts after expiration, the worker stops and reports that a new approval is needed. The timestamp when a user clicked a button must not extend the decision's validity.

### 8.2. Approval is consumed to create an immutable execution before expiration

In an alternative design, the system may perform full validation and commit an execution before expiration. The committed command carries the exact account, action, plan revision, and execution ID. The worker subsequently only completes that command and cannot add actions or change targets.

This design must additionally specify command processing timeouts, cancellation conditions, and handling if risk changes before external side effects occur. Never turn an unexecuted command into an indefinite reservation bypassing approval expiration.

If an action at the identity provider started before expiration and only returned a response after expiration, approval expiration does not automatically undo changes that already occurred. The system must reconcile results by execution ID. Never automatically invoke it again as a new action merely because waiting for the first response timed out.

A local database transaction also does not make an external service call atomic with the database. Clear retry handling, reconciliation, and cancellation policies are needed at this boundary.

## 9. Illustrative expiration check in Java

The example below illustrates only evaluating the time window and state of a single approval. It does not yet include evidence, tenant, permission, approver-count, or consumption transaction checks.

```java
import java.time.Clock;
import java.time.Instant;

enum ApprovalState {
    APPROVED,
    CONSUMED,
    REVOKED,
    SUPERSEDED
}

enum ApprovalWindowDecision {
    WITHIN_WINDOW,
    NOT_ACTIVE,
    NOT_YET_VALID,
    EXPIRED,
    INVALID_WINDOW
}

record ApprovalWindow(
        ApprovalState state,
        Instant notBefore,
        Instant expiresAt) {
}

final class ApprovalExpirationPolicy {
    private final Clock clock;

    ApprovalExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    ApprovalWindowDecision evaluate(ApprovalWindow approval) {
        if (!approval.notBefore().isBefore(approval.expiresAt())) {
            return ApprovalWindowDecision.INVALID_WINDOW;
        }
        if (approval.state() != ApprovalState.APPROVED) {
            return ApprovalWindowDecision.NOT_ACTIVE;
        }

        Instant now = clock.instant();
        if (now.isBefore(approval.notBefore())) {
            return ApprovalWindowDecision.NOT_YET_VALID;
        }
        if (!now.isBefore(approval.expiresAt())) {
            return ApprovalWindowDecision.EXPIRED;
        }
        return ApprovalWindowDecision.WITHIN_WINDOW;
    }
}
```

Values in `ApprovalWindow` must be loaded from authoritative, validated data—never taking state or expiration claimed by a browser. `Clock` is a server dependency making time retrieval explicit; it does not by itself guarantee clock synchronization across all servers.

Returning `WITHIN_WINDOW` only means the time window is appropriate at evaluation time. It is not a final decision permitting recovery and must not be cached indefinitely. If workers race, evaluation must be coordinated with state updates as described earlier.

A background job flipping `APPROVED` to `EXPIRED` at millisecond precision is not required for the check to be effective. The authorizing service must compare timestamps itself, while background jobs can serve display, notifications, and policy-driven cleanup.

## 10. Multiple approvers and approval rounds

If policy requires multiple approvers, having once collected enough signatures does not prove enough valid decisions still remain now.

Example case requiring two independent approvers:

| Approver | Granted at | Expires at | State at 10:16 |
|---|---|---|---|
| A | 10:00 | 10:15 | Expired |
| B | 10:10 | 10:25 | Within window |

At 10:16, execution cannot proceed by arguing "two approvals already existed." Only one decision remains within its window, unless the system already committed a valid execution earlier under separately specified semantics.

Under a policy where all approvers are mandatory, combined usability cannot exceed the earliest-expiring decision in the mandatory set. Under a threshold policy selecting enough from a larger pool, determine the subset of decisions that are still valid, independent, and properly scoped at grant time; do not simply take the minimum expiration across all historical decisions.

When a decision expires, never automatically combine a signature from an old round with a signature from a new round if policy requires approving the same round. `approvalRound`, plan revision, and evidence revision help prevent mixing decisions over mismatched content.

If the case has a rejection decision, handling must follow round policy. Never silently drop a rejection from counts just to reach the required number of yes votes.

## 11. Re-requesting approval and handling duplicate requests

When an approval expires, the proper flow is to re-evaluate current conditions and create a new decision or new round per policy. Never simply update `expiresAt` on the old decision, because doing so alters historical meaning.

Items to re-check may include whether the device is still lost, whether evidence remains fresh, whether account privileges were elevated, whether contact channels changed, and whether new abuse signals appeared.

The new decision should link to the expired decision or round to explain why re-approval was needed. Old history remains preserved under appropriate retention and access policies.

Resending reminder emails, refreshing the page, or retrying an API call after a network error should not reset the validity clock. A retry with the same request ID must return the already-created result or object rather than silently minting a new approval with a longer deadline.

If a user repeatedly requests re-approval, apply abuse controls and prevent pressure that induces approvers to rubber-stamp approvals out of habit. Rate limits and escalation must fit context rather than using an arbitrary rule that locks out legitimate users facing real issues.

## 12. Relationship to recovery tokens and sessions

Designs must choose one of the action-appropriate semantics below and state it explicitly.

### 12.1. Approval only authorizes issuing a grant

The approval is checked and consumed when issuing a restricted recovery grant. The grant has its own expiration, purpose, and revocation conditions. It must never become a full login session.

If the grant can outlive approval expiration, that must be intentional per policy. Bound the duration and impact of the grant so it does not create an unbounded path extending privileges. The system must still be able to revoke the grant if risk emerges or the case is cancelled.

### 12.2. Approval must remain valid when the grant is used

If policy requires the approval to stay valid through consumption, grant expiration can be capped by approval expiration while consumption also checks authoritative state.

Merely setting the token's `expiresAt` equal to the approval expiration does not cover every case. The approval could be revoked early or the plan superseded, so current-state checks may still be needed alongside timestamp comparisons.

### 12.3. Do not equate approval expiration with session revocation

Once recovery completes validly and the user holds a normal login session, the old approval reaching its expiration does not mean that session must be revoked. Sessions are governed by corresponding authentication and risk policies.

Conversely, if an approval is discovered to have been abused, resulting grants, new factors, and spawned sessions must be handled under incident response procedures. Natural expiration of a record does not erase the effects of an action that already took place.

## 13. Timeline illustration

Suppose policy for a case allows using an approval from 10:00 until before 10:15. The milestones below illustrate how the authorization point is determined.

```text
10:00           10:14:50       10:15:00       10:15:20
  |                 |              |               |
Approval        Request sent   Expiration     Worker picks up
granted         to queue                      task
```

If queuing merely accepts the request, the worker at 10:15:20 must refuse to use the old decision and require re-approval. Clicking a button at 10:14:50 does not reserve execution authority.

If the system already performed full validation and committed an immutable execution at 10:14:50, the worker must process according to that execution's own timeout and cancellation policy. Operators should see a "committed for execution" state distinct from "pending approval check."

At exact 10:15:00, any new capability grant is blocked under the half-open interval convention. Even if the UI still shows one second left due to update lag, the server relies on authoritative time and state.

## 14. Notifications, audit trail, and data cleanup

The UI should display expiration clearly, along with current state and how to request re-approval. On expiration, messages should explain that the decision can no longer authorize new actions, rather than reporting a generic "system error."

Expiration reminder notifications should not contain recovery tokens or sensitive evidence data. Notification links route authorized actors to a protected function; they do not replace server-side authentication, authorization, and expiration checks.

Logs should distinguish:

- With which deadline, policy version, and plan version the approval was granted.
- When use of the approval was requested and what decision resulted.
- Which execution consumed the approval if a one-time model applies.
- Whether the decision was revoked, superseded, or expired naturally.
- Whether re-approval was requested and how it links to prior history.

There is no need to log an expiration event on every page view. Business state transitions or usage decisions can be logged by design, while avoiding duplicate records that look as though approval was re-issued.

Cleaning up expired data is a storage task, not the sole mechanism blocking usage. Do not immediately delete every expired decision if the case is still needed for review or investigation. Data retention periods must be defined separately from approval usability periods.

## 15. Design mistakes to avoid

| Mistake | Consequence |
|---|---|
| Hiding buttons only when browser timer hits zero | APIs can still accept and execute expired approvals |
| Relying solely on background jobs to flip state | Overdue decisions remain usable when jobs lag |
| Extending expiration on page refresh or email resend | Privileges can be prolonged without a new decision |
| Checking only before entering a queue | Requests execute long after conditions have changed |
| Checking timestamps without binding to state updates | Multiple workers can create multiple executions |
| Using an old approval for a new plan | Approvers never agreed to the actual action |
| Combining expired approvals with new ones to meet count | Defeats the meaning of time windows and approval rounds |
| Treating expiration as undoing actions already taken | Credentials or sessions are not handled per actual state |

A sound expiration mechanism defines which object expires, which clock is authoritative, and which step consumes the decision. Combined with scope, evidence, risk, one-time capability, and session controls, approval expiration genuinely limits the window for altering an account.
