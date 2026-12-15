# Administrator approval expiry

## 1. Why must account recovery approvals expire?

In an administrator-assisted account recovery workflow, an authorized person may confirm that a request is permitted to proceed. For example, a user loses their MFA phone and has no backup passkey; support staff collect evidence, and an administrator then approves granting a capability to re-enroll an authentication factor.

That approval is made based on information at a point in time: requester identity, examined evidence, account status, approver permissions, and observed risk level. If the system allows an approval to be used days later without re-checking, those conditions may have changed. The account might now be under attack, the administrator might have lost permissions, or the recovery request might have changed its delivery destination.

**Administrator approval expiry** is the mechanism that places a time limit on using an approval decision. After that limit, the decision remains as an audit record but no longer grants authority to execute a new recovery action.

For the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` service, approval should be treated as one component of a secure recovery decision, combined with identity verification, risk assessment, single-use tokens, abuse prevention, and session controls. It is not a privilege that bypasses all remaining checks.

### Opening scenario

A recovery request has the following timeline:

| Time | Event |
|---|---|
| 09:00 | User opens MFA recovery request |
| 09:12 | Identity evidence is checked |
| 09:20 | Administrator approves, valid until 09:35 |
| 09:25 | System detects signs of session hijacking |
| 09:40 | A worker picks up the recovery job from the queue |

If the worker only checks `approved = true`, it may execute an action that is both expired and no longer appropriate for the current risk. Proper checks must cover expiration, scope, request state, and security conditions still valid at the time of the execution decision.

## 2. Distinguishing related deadlines

A recovery flow typically has multiple deadlines. They serve different purposes and must not be collapsed into a single ambiguous `expiresAt` field.

| Deadline | What does it limit? | Upon expiration |
|---|---|---|
| Recovery request lifetime | Window for processing a specific request | Stop processing the stale request via the normal flow |
| Administrator decision deadline | Window in which an approver may respond to an approval invitation | Invitation expires; no decision was granted |
| Approval validity window | Window in which an approved decision may be used | Decision can no longer grant new authority |
| Evidence freshness | Window in which evidence is considered still applicable | Must re-collect or re-verify per policy |
| Recovery capability lifetime | Window for using a restricted capability issued after approval | Cannot use that capability to complete recovery |
| User-delivered token lifetime | Window in which a single-use token may be redeemed | Token is rejected even if the approval record still exists |
| Post-recovery session lifetime | Window in which an issued session is allowed to operate | Session must be refreshed or terminated per session policy |

For example: an approval invitation expires at 10:30, the administrator approves at 10:10, and the decision is usable until 10:20. The invitation's 10:30 deadline does not make the decision valid until 10:30.

Similarly, an unexpired recovery token does not prove that the approval, account, or risk level remains valid. If the system requires the approval to still be valid when redeeming the token, the backend must verify that condition at token redemption.

## 3. Precisely defining an effective approval

A decision should bind to a specific request and a specific action. An illustrative set of attributes:

```text
approvalId
tenantId
accountId
recoveryRequestId
requestVersion
action
actionPayloadDigest
evidenceVersion
policyVersion
approvedBy
approvedAt
expiresAt
state
revokedAt
consumedByOperationId
```

Key meaning of each group:

- `tenantId`, `accountId`, `recoveryRequestId`: prevent cross-organization, cross-account, or cross-request use.
- `requestVersion`, `action`, `actionPayloadDigest`: bind the approval to the exact version and action content. Approving MFA re-enrollment does not automatically allow changing primary email or escalating admin privileges.
- `evidenceVersion`, `policyVersion`: record the basis for the decision and the applied policy. How changes to these versions are handled must be clearly defined.
- `approvedBy`: supports approver checks, separation of duties, and auditing.
- `approvedAt`, `expiresAt`: describe the window during which the decision may be used.
- `state`, `revokedAt`, `consumedByOperationId`: control revocation, single-use, and safe retries.

Do not store full documents or authentication secrets in the approval record just to prove approval occurred. Evidence references require dedicated access controls and retention policies. A hash of the action payload also does not replace controlling sensitive data fields.

With `t` as the server-determined decision timestamp, the time condition should use a half-open interval:

```text
approvedAt <= t < expiresAt
```

At exact `t = expiresAt`, the approval has expired. This convention prevents one component from using `<=` while another uses `<` at the same time boundary.

A complete check can be expressed as:

```text
usable(approval, request, operation, t) =
    approval.state == APPROVED
    AND approval.approvedAt <= t
    AND t < approval.expiresAt
    AND approval.revokedAt is absent
    AND approval has not been consumed
    AND approval belongs to request.tenantId and request.accountId
    AND approval.recoveryRequestId == request.id
    AND approval.requestVersion == request.version
    AND approval.action == operation.action
    AND approval.actionPayloadDigest == digest(operation.payload)
    AND request is still eligible for recovery
    AND current policy accepts the approval and its evidence
    AND current risk checks permit the operation
```

This describes design invariants, not an expression allowing API caller authorization checks to be skipped. The caller must still be authenticated and permitted to perform the exact operation on the exact resource.

## 4. Choosing expiration based on risk and approval basis

There is no single TTL suitable for every type of recovery. Re-granting access to a production admin account differs from assisting a standard account that still holds one trustworthy authentication factor.

Factors to consider include account sensitivity, type of granted action, evidence quality, rate of risk change, and realistic time for the user to complete the next step. A short TTL shrinks the window for using stale decisions, but if too short it causes frequent re-approvals and increases support load. Tune using operational data rather than extending automatically whenever requests are slow.

One way to compute the deadline at approval time:

```text
expiresAt = min(
    approvedAt + approvalTtlForThisAction,
    recoveryRequest.expiresAt,
    evidenceUsableUntil,
    applicableHardDeadline
)
```

Only include in `min` the limits actually defined by policy for that decision. If the computed deadline is not after `approvedAt`, the system must not create a usable approval; it should require re-checking or close the request with the corresponding reason.

Illustrative example, not standard deployment values: at 14:00, policy permits an approval validity of 20 minutes; the recovery request expires at 14:12; evidence is accepted until 14:30. The decision's expiration is 14:12, not 14:20.

### Do not extend by editing timestamps

A support agent must not edit `expiresAt` on an old decision to “give the customer more time.” That alters the meaning of an already-approved event and makes it hard to determine what the administrator actually approved.

When more time is needed, create a new decision round after re-checking necessary conditions. The new record references the prior decision if needed, with a new approver, basis, and deadline. The prior decision is preserved intact in history.

Viewing pages, clicking resend notification, network retries, or rerunning jobs must not automatically extend approval lifetime. This is not an interactive session with sliding renewal.

## 5. Lifecycle and validity states

A simple model for each approval round:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Approved: Administrator approves
    Pending --> Rejected: Administrator rejects
    Pending --> Expired: Decision wait timeout
    Pending --> Cancelled: Request cancelled
    Approved --> Consumed: Single-use execution authority granted
    Approved --> Revoked: Decision revoked
    Approved --> Expired: Usage window expired
    Approved --> Cancelled: Request no longer valid
```

The `Expired` state may be physically written by a background job or inferred from time. Regardless of storage strategy, the execution path must check expiration itself. A record still bearing `state = APPROVED` does not mean it is still valid if `expiresAt` has passed.

Distinguishing two concepts avoids confusion:

- **Stored state** serves lifecycle tracking, search, and reporting.
- **Validity at time of use** is the full evaluation of time, scope, revocation, consumption, and request conditions.

Expiration jobs only clean up operational state and emit notifications. If the job stops running, recovery authority must still expire on time via backend checks.

Do not revert `Consumed` back to `Approved` when email delivery fails. The granted capability must be managed via an operation record and separate retry mechanism; reverting the decision could create an unintended second grant.

## 6. Where to check in the processing flow?

Checking when rendering the admin screen helps operators see whether a decision is still usable. However, the authoritative decision check lives on the backend, where the system actually grants authority or mutates credentials.

```text
Open request
    → verify identity and assess risk
    → administrator approves with expiration
    → backend checks current conditions
    → consume approval and issue one bounded recovery capability
    → user executes the permitted recovery step
    → apply session policy and security notifications
```

Before granting authority, the backend must read authoritative data sources. Results from caches, approval emails, or information snapshots inside a job are insufficient to prove the approval remains valid. Fast checks at an API gateway or UI are only aids, not replacements for the final check.

### Two valid designs with different semantics

**Design A: approval must remain valid at the final operation.** When the user redeems the token to re-enroll MFA, the system re-checks the approval. Token lifetime must be capped accordingly; an unexpired token is still rejected if the approval has expired or been revoked.

**Design B: approval issues a separate recovery capability.** While the approval is valid, the system consumes it once to create a capability with a narrow scope and its own expiration. That capability is then verified at the final operation. The approval decision was already used before expiration, so passage of the approval's time does not implicitly delete the issued capability. Policy must define how long the new capability lives and which events revoke it.

Do not implicitly mix the two designs. If business requirements demand all steps finish before approval expiration, the resulting capability's lifetime must be capped by that deadline and the final execution path must enforce the corresponding constraint. If the resulting capability is allowed to live longer, record that as an intentional authority handoff rather than an accidental side effect of a queue.

## 7. Atomic execution to prevent post-expiry use and double use

A common mistake is separating read and update operations:

```text
1. Read approval: still valid.
2. Wait to call another service.
3. Generate recovery token.
4. Mark approval as used.
```

Between step 1 and step 3, the approval may expire or be revoked. Two workers could also both read “unused” and both grant authority. This is the flaw of checking first and using later after conditions have changed.

A safe execution unit needs a clear decision point. For example, within a transaction in the same database:

1. Lock or version-check the request and approval in a consistent order.
2. Determine the decision timestamp after acquiring locks, using an agreed server-side time source.
3. Check expiration, request version, action scope, revocation, and related conditions.
4. Transition the approval from unused to used via a conditional update.
5. Create a restricted recovery capability, operation record, and outbox event in the same transaction.
6. Commit, and only then hand off notifications to the delivery system.

Holding locks and checking conditions on the same write path prevents two workers from consuming the same decision. Updates that invalidate the request must also participate in the same locking or version-control mechanism; locking only the approval while letting the request be freely edited elsewhere is insufficient.

The SQL below illustrates a conditional update, not a complete transaction:

```sql
UPDATE recovery_approval
SET state = 'CONSUMED',
    consumed_at = :decision_time,
    consumed_by_operation_id = :operation_id
WHERE approval_id = :approval_id
  AND tenant_id = :tenant_id
  AND account_id = :account_id
  AND recovery_request_id = :request_id
  AND request_version = :request_version
  AND action = :action
  AND action_payload_digest = :payload_digest
  AND state = 'APPROVED'
  AND revoked_at IS NULL
  AND consumed_by_operation_id IS NULL
  AND approved_at <= :decision_time
  AND expires_at > :decision_time;
```

`:decision_time` must be obtained by the backend from an authoritative time source at the decision point; do not take it from the user request or a job timestamp. Scope parameters must come from the verified request rather than trusting ID strings sent by the client.

If the updated row count is 0, the system must not proceed to grant authority based on stale reads. If a successful operation already exists with the same idempotency key and identical content, the system may return that operation's state per retry policy. Otherwise, read current state to classify the denial reason.

After this update, inserting the recovery capability must succeed in the same transaction or all changes must roll back. If updating the approval and creating the capability reside in two independent databases, a local transaction cannot solve atomicity between them; a dedicated capability-issuance and retry protocol is needed.

### Decision time versus commit time

A transaction might decide consumption at 09:34:59 and commit at 09:35:01, while the deadline is 09:35:00. If policy defines validity at the atomic decision point, committing slightly later does not automatically invalidate a pre-expiry decision. Document these semantics clearly and bound transaction processing time.

If policy requires validity at the moment of changing the authentication factor, an early check at the capability-issuance step must not be used as substitute proof. The system must place the decision check at the final operation or apply an equivalent enforcement mechanism with clear time constraints.

## 8. Illustrating time checks in Java

The snippet below illustrates the pure check. It does not itself provide transactions, locking, risk evaluation, or API authorization.

```java
import java.time.Instant;
import java.util.Objects;

enum ApprovalState {
    APPROVED, CONSUMED, REVOKED, EXPIRED, CANCELLED
}

record ApprovalWindow(
        Instant approvedAt,
        Instant expiresAt,
        ApprovalState state,
        Instant revokedAt,
        String consumedByOperationId) {
}

final class ApprovalTimePolicy {
    static boolean isUsableAt(ApprovalWindow approval, Instant decisionTime) {
        Objects.requireNonNull(approval);
        Objects.requireNonNull(decisionTime);

        Instant start = approval.approvedAt();
        Instant end = approval.expiresAt();

        if (start == null || end == null || !end.isAfter(start)) {
            return false;
        }
        if (approval.state() != ApprovalState.APPROVED
                || approval.revokedAt() != null
                || approval.consumedByOperationId() != null) {
            return false;
        }

        return !decisionTime.isBefore(start) && decisionTime.isBefore(end);
    }
}
```

At the application layer, an illustrative flow might look like:

```text
consumeApproval(command):
    authenticate caller and tenant scope
    look up prior operation by idempotency key
    if an operation with matching content exists:
        return recorded state, issue no extra capability

    begin transaction:
        lock request and approval in canonical order
        read decisionTime from authoritative time source
        check state, expiration, and request version
        check scope, evidence, approval authority, and current policy
        deny if risk or account state disallows
        conditional update: APPROVED → CONSUMED
        create recoveryGrant with policy-computed scope and expiresAt
        write operation + outbox event
    commit

    return operation state
```

If an injected `Clock` is used in Java to support testing, ensure that source aligns with where the decision is executed. Do not check against the application clock and then write using another condition based on the database clock without a consistent design. A convenient time abstraction does not by itself resolve clock skew across machines.

## 9. Multiple administrators and individual decision deadlines

A sensitive action may require two independent approvers. In that case, counting “there were two yes votes at some point” is insufficient. At the time of use, there must be enough currently valid approvals, in the right roles, from distinct individuals as required, all approving the same content.

For example, policy requires two approvals to grant MFA re-enrollment authority for a privileged account:

| Approver | Approval time | Expiration |
|---|---|---|
| A | 10:00 | 10:15 |
| B | 10:10 | 10:25 |

If only these two approvals exist, the eligible window is from 10:10 until before 10:15. B approving late does not extend A's vote to 10:25.

When more than the minimum number of approvals exist, the system selects a subset satisfying policy at the decision point, records the exact approvals used, and consumes them atomically with the operation. It is not always necessary to take the earliest expiration across all existing votes if policy only needs a subset; conversely, if a specific role is mandatory, an expired vote from that role cannot be replaced with an unauthorized vote.

Rules such as prohibiting the requester from self-approving, forbidding duplicate approvers, and requiring current admin permissions must still be checked separately. TTL does not replace separation of duties.

## 10. Revocation and request changes during the validity window

Not having reached `expiresAt` does not mean a decision must be accepted. Certain changes can invalidate a decision early:

- The request is cancelled, rejected, or the account enters an investigation state.
- The delivery destination, action type, or material evidence of the request changes.
- Forged evidence, a leaked token, or suspected hijacking of the requester's session is discovered.
- The approver has authority revoked under a policy applicable to pending decisions.
- A new policy requires higher evidence levels or more approvers for that action.

Not every text edit must invalidate an approval. For instance, fixing a typo in operational notes might not affect approved content. The system must define which fields increment a security-relevant `requestVersion` or change the action digest.

For policy and administrator permission changes, specify whether old decisions remain accepted or must be re-approved. Do not assume old decisions are preserved simply because `policyVersion` was stored; the version field aids traceability, while acceptance rules must be enforced.

If an approval already created a recovery capability under Design B, revocation must also consider the resulting capability. Changing only the approval record to `REVOKED` while leaving the issued token or capability usable may fail to meet the revocation objective.

## 11. Queues, retries, and single-use semantics

Queues can be slow, redeliver, or deliver duplicates. A job created within the validity window must not be treated as reserving execution authority indefinitely.

Job payloads should reference the request, approval, or operation to process. When picking up a job, the worker reads authoritative state and verifies that the step it intends to perform is still permitted. Do not put `approved = true` in the payload and use that value as a final decision.

Two retry scenarios must be separated:

**Authority never successfully granted:** if the approval has expired, retries must be rejected or routed to a re-approval flow. Do not issue new authority simply because the previous submission started before the deadline.

**Authority successfully granted but client missed the response:** a retry with the same idempotency key can read back the committed operation. This returns the result of an earlier operation, not a second consumption of the approval. The key must be bound to the tenant, caller, and content digest; the same key with different content must be rejected.

The granted capability remains subject to its own expiration and revocation status. Returning a succeeded operation does not allow reviving an expired token, issuing extra tokens automatically, or bypassing authentication when reading results. Do not write raw tokens into logs or outbox events; secret delivery mechanisms must be designed with appropriate protection.

If a notification arrives late after capability expiration, the system should not present a link as still usable. The notification flow can check current state to pick appropriate content, while the backend remains the decider of whether the link is valid.

## 12. Time, timezones, and operational interfaces

Store absolute timestamps, standardize representation across components, and convert to the operator's timezone upon display. A string such as `09:30` without a date and timezone is insufficient to define an approval deadline.

The interface should display both the exact expiration timestamp and current status. Countdown timers aid usability but are only advisory because browser clocks can drift and state may change after page load.

Operational principles:

- Do not use browser-reported `expiresAt` or current time as the basis for granting authority.
- Monitor time synchronization of infrastructure participating in decisions. Clock skew can cause inconsistent decisions near boundaries.
- Define timestamp precision and shared comparison rules. Avoid UI rounding to minutes while operators think they still have a full minute to act.
- Do not add an implicit post-expiry grace period. If an approved grace rule exists, it must be an explicit part of time policy and applied consistently.
- When required data to verify validity cannot be read, do not infer from a stale copy that the approval remains valid.

User-facing messages should explain the next action without leaking sensitive details about risk assessment or account existence to unverified callers. For example, in an authenticated support session: “The approval decision has expired. The request needs to be reviewed again before proceeding.”

## 13. Auditing and operational metrics

Approval history must make it possible to answer who approved, which action was approved, based on which request version, valid from when to when, and whether the decision was used before expiration.

Illustrative events:

```text
ADMIN_APPROVAL_GRANTED
ADMIN_APPROVAL_REJECTED
ADMIN_APPROVAL_REVOKED
ADMIN_APPROVAL_CONSUMED
ADMIN_APPROVAL_EXPIRED
ADMIN_APPROVAL_USE_DENIED
```

Each event may contain the request ID, approval ID, operation ID, actor, event timestamp, and reason code. Distinguish `occurredAt` from when the system receives or records the event, since queued events can arrive late. When a background job detects expiration minutes later, it must not record it as though authority only expired when the job ran; the actual expiration remains `expiresAt`.

Do not put OTP codes, raw recovery tokens, MFA secrets, or document scans in logs. Restrict access to history because data about recovery workflows can also be sensitive.

Useful metrics include the rate of approvals expiring before use, time from approval to consumption, queue latency, re-approval counts, and attempts to use expired or revoked decisions. A high expiration rate may indicate overly slow workflows, unsuitable TTLs, or abusive behavior; analyze root causes before changing policy.

## 14. Scenarios requiring explicit design

The following table describes desired behavior so implementers understand the mechanism's boundaries. These are illustrative scenarios for the lesson, not reports of executed system tests.

| Scenario | Desired behavior |
|---|---|
| Used just before deadline, all conditions valid | Approval can be consumed once |
| Used at exact `expiresAt` | Reject due to expiration |
| Job queued before deadline but runs after deadline | Re-check and reject granting new authority |
| Two workers consume concurrently | At most one operation receives authority from that decision |
| Decision revoked before use | Reject even if timestamp has not expired |
| Request changes delivery target after approval | Enforce version-change rules and re-approve if needed |
| Required vote count previously met, but one mandatory vote expired | Do not treat as eligible at time of use |
| Expiration job stops running | Authority-granting path still rejects expired decisions |
| Retry after a committed operation | Return corresponding operation state, do not grant authority twice |
| Retry with same key but different account or action | Reject scope or content conflict |
| Resend approval email | Do not extend deadline or create extra capabilities outside policy |
| Unable to determine authoritative time or state | Do not grant authority based on guesswork |

## 15. Common design mistakes

**Storing only an `approved` flag.** This flag does not describe timestamps, scope, or consumed state. A decision with clear basis and lifecycle must be modeled.

**Only hiding UI buttons upon expiration.** Callers can still send requests directly or use stale pages. The backend must check at the authority-granting point.

**Trusting job creation time.** A pending job is not an already-granted recovery capability. To preserve the outcome of a pre-expiry decision, create a durable capability or operation with clear semantics.

**Assuming an unexpired OTP means all conditions are valid.** An OTP only proves the condition it was designed to prove. It does not automatically refresh administrator approvals or identity evidence.

**Extending via retries or directly editing old records.** This blurs the original decision and can create an unbounded recovery window. A new traceable decision round is required.

**Running multiple separate checks and writing later.** Check results can become stale before the action occurs. An atomic mechanism or execution protocol proven compatible with where state is stored is needed.

**Treating approval expiry as revoking all sessions.** Consumed approvals and issued sessions are different objects. Invalidating sessions, recovery capabilities, or new factors must follow dedicated policies and link to the security event being handled.

Approval expiry makes recovery authority time-bounded; it is only effective when bound to the exact request, exact action, and a controlled single execution. The backend decision point must verify current conditions, while decision history is preserved to explain why the system allowed or denied the operation.
