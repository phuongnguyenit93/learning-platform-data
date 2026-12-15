# Approval rejection

## 1. What does approval rejection mean?

In an account recovery workflow, an approval request proposes allowing specific changes such as resetting a password, replacing an MFA enrollment, or registering a replacement passkey. **Approval rejection** is the act of an authorized actor declining that proposal under the review policy applicable to the request.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, a rejection outcome must block the proposed recovery capability, preserve the decision audit trail, and inform the requester of allowed next paths. It does not by itself confirm the requester is an attacker, nor does it automatically authorize locking or deleting the underlying account.

Two events must be distinguished:

- **A rejection vote**: one reviewer's decision on a specific proposal revision.
- **Request rejected**: the terminal outcome when the request's decision rule has been satisfied.

In a single-approver model, both events usually occur together. In a multi-approver model, one vote may immediately terminate the request or merely be recorded while review continues, depending on policy.

For example: an MFA replacement proposal requires two reviewers. If policy specifies that any single rejection terminates the request, the first rejection vote acts as a veto. If policy requires two rejection votes, the first vote is insufficient to transition to the terminal state. The backend must enforce the chosen rule; the UI must never infer finality from button clicks.

## 2. Distinguish rejection from other outcomes

Do not use "Reject" for every situation that cannot yet be approved.

| Outcome | Meaning | Proper effect |
|---|---|---|
| `REJECT` | Authorized reviewer declines current proposal | Record vote; may terminate request per policy |
| `REQUEST_INFORMATION` | Permitted type of additional information needed | Move to awaiting info or create new revision per contract |
| `ESCALATE` | Current handler lacks authority or specialist review is needed | Re-route while maintaining recovery restrictions |
| `EXPIRED` | Request passed its deadline | Accept no further decisions for that request |
| `CANCELLED` | Request cancelled via a valid action | Terminate proposal without simulating a rejection vote |
| System error | Operation incomplete due to outage | Report indeterminate outcome or allow retry; do not auto-record rejection |

State and event names here are illustrative. What matters is storing the true business semantics.

If the evidence viewer suffers a network error, staff do not yet have enough data to decide. Never record "invalid evidence" merely because an image failed to load. If unresolved conflict signals exist, a specialized escalation path may be more appropriate than a fraud label.

Approval rejection also differs from a support denial of the entire case. A request may be rejected because the proposal was overly broad while the case is still allowed to gather more evidence. Policy may also state that this rejection ends the current recovery path altogether. Both objects must have separate states and transition rules.

## 3. Invariants to preserve

A secure design maintains the following conditions:

1. Only someone currently authorized for the exact request and tenant may cast a rejection vote.
2. Votes bind to the exact revision and proposal content the reviewer actually inspected.
3. The same person cannot both approve and reject within the same review round if policy allows only one decision.
4. A request in a terminal state cannot be overwritten into another outcome by a late HTTP request.
5. Once a request is rejected, it cannot be used to issue or consume recovery capability.
6. All account changes require backend authorization checks rather than relying on a hidden UI button.
7. A rejection decision does not automatically lock the account, alter credentials, or revoke sessions outside the permitted scope.
8. Retries do not create extra votes, duplicate terminal events, or unintended repeat notifications.
9. Decision history is preserved for appeals or subsequent review rounds.

An unguessable request ID reduces guessing risk. It does not replace authorization checks. Anyone holding a link must still be authenticated and authorized under the product's mechanisms.

## 4. Checking authority before accepting a vote

At the moment a reviewer clicks reject, the system must re-verify:

- Whether the actor's identity and session remain valid.
- Whether the person holds authority to review this recovery type and account tier.
- Whether the actor's tenant matches the request's tenant.
- Whether the person belongs to the current review route and has no scope restrictions.
- Whether policy requires re-authentication or a strong factor before deciding.
- Whether proposer-approver separation rules are satisfied.
- Whether the request is still pending review, unexpired, and not superseded.

The approver list captured at request creation serves routing and auditing. It does not automatically guarantee current authority: an employee may have changed teams or had privileges revoked.

A recovery requester must never add themselves to the approver list via a new email address. Likewise, a note claiming "manager approved me to handle this" does not replace system authorization checks.

If authority was lost, do not record the vote first and return an error afterward. The system must reject processing the request while avoiding leaking additional data the person is no longer permitted to view.

## 5. Binding the decision to exact content

Reviewers must know clearly what they are rejecting:

```text
Request: ar_example_608
Proposal revision: 4
Requested actions: REPLACE_MFA_ENROLLMENT
Evidence assessment: assessment_example_311_v2
Risk assessment: risk_example_924_v3
Policy version: recovery-policy-example-v6
```

Do not display merely a "Reject account" button. What is under review is a scoped proposal, not the account owner's entire standing.

When submitting a decision, the client can include the revision and request version it read. The backend checks against current data. If the proposal changed from password reset to MFA replacement, never apply a decision from the old screen to the new payload.

A simple design choice is making the proposal payload immutable after submission. Changing scope, delivery channel, or material evidence creates a new revision or review round. Old votes remain in history without automatically carrying over to the new revision.

For supplemental evidence that does not alter the payload, policy must still define whether reviewers are required to re-read. Never allow a vote to be recorded against documents the reviewer never had a chance to inspect.

## 6. Single-vote and multi-vote rules

Common models carry different semantics:

| Model | When does rejection terminate the request? | What must be defined |
|---|---|---|
| Single decider | When one eligible reviewer rejects | How the authorized decider is chosen |
| Single veto | When at least one valid rejection vote arrives while pending | Scope and timing during which veto remains valid |
| Rejection threshold | When enough distinct reviewers reject | Threshold, eligible set, and conflict handling |
| Final decider | Group votes are advisory; designated decider concludes | Separation between advisory votes and binding decision |

Approval thresholds and rejection thresholds must be designed together. Never write "two approvals approve" in one service and "one rejection rejects" in another without specifying termination precedence.

For example, if the system finalizes immediately after two approval votes, a third reviewer sending a rejection after finalization is no longer a valid veto for that request. If business rules require every mandatory reviewer to retain veto power before approval, the system must wait for all required actors or a defined review window; it cannot simultaneously finalize early and guarantee future votes can reverse it.

If multiple termination conditions can become true concurrently, policy must specify resolution order—for example, prioritizing rejection when evaluating an unfinalized vote set together. Both recording votes and evaluating outcomes must follow a system-enforced serialization order so nodes do not reach conflicting conclusions from different snapshots.

Never silently change thresholds mid-flight. When membership or policy changes substantially, cancelling and opening a new review round may be necessary. Emergency overrides require explicit rules and dedicated audit trails.

## 7. Illustrative rejection threshold check in Java

The snippet below answers one question only: whether a set of validated rejection votes reaches the rejection threshold. It does not evaluate approval conditions, authorize the caller, or update the database.

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class RejectionThreshold {
    public boolean reached(
            Set<UUID> eligibleReviewers,
            Set<UUID> validatedRejectingReviewers,
            int requiredRejectVotes) {
        Objects.requireNonNull(eligibleReviewers);
        Objects.requireNonNull(validatedRejectingReviewers);

        Set<UUID> eligible = Set.copyOf(eligibleReviewers);
        Set<UUID> rejected = Set.copyOf(validatedRejectingReviewers);

        if (eligible.isEmpty()
                || requiredRejectVotes < 1
                || requiredRejectVotes > eligible.size()) {
            throw new IllegalArgumentException("Invalid rejection threshold");
        }

        if (!eligible.containsAll(rejected)) {
            throw new IllegalArgumentException("Reviewer outside eligible set");
        }

        return rejected.size() >= requiredRejectVotes;
    }
}
```

In a single-veto model, `requiredRejectVotes` equals 1. In a threshold model, the value comes from server-side policy, never from user JSON.

`validatedRejectingReviewers` must be aggregated from validated votes: matching request, matching revision, proper authority, and not excluded under policy. Never accept this list directly from the client.

Using `Set` avoids counting the same person ID multiple times during evaluation. However, preventing duplicate vote writes still requires constraints at the persistence layer; you cannot rely solely on converting a list into a `Set` after already accepting conflicting decisions.

Returning `false` only means **the rejection threshold has not been reached**. It does not mean approved. The full decision flow still checks approval conditions, expiration, case state, and termination precedence under policy.

## 8. API for receiving rejection decisions

An illustrative endpoint for the review tool:

```http
POST /recovery-approval-requests/ar_example_608/decisions
Content-Type: application/json
Idempotency-Key: rejection-example-771

{
  "proposalRevision": 4,
  "expectedVersion": 12,
  "decision": "REJECT",
  "reasonCode": "EVIDENCE_REQUIREMENTS_NOT_MET",
  "comment": "Evaluated evidence does not meet requirements for this route."
}
```

The reviewer's identity comes from the authenticated session. The server must not let the client dictate `reviewerId`, tenant, existing vote counts, or the request's terminal state.

If cookies are used, state-changing endpoints require appropriate anti-CSRF protection. Email links only open the page; never use GET to record votes, because email scanners may prefetch links automatically.

Responses should distinguish recording a vote from terminating the request:

```json
{
  "decisionRecorded": true,
  "recordedDecision": "REJECT",
  "requestState": "PENDING_REVIEW",
  "message": "Decision recorded; review round has not concluded."
}
```

If this vote satisfies termination conditions, `requestState` can be `REJECTED`. Never return the same "recovery rejected" message for both situations.

Details such as vote counts, identities of other reviewers, and internal rationales should appear only when the caller is authorized. APIs serving the recovery requester should have a separate response contract to avoid exposing review structure or anti-fraud data.

## 9. Transaction for recording a vote and finalizing rejection

A resilient rejection operation typically includes:

1. Authenticate, authorize, and perform basic input validation.
2. Start a transaction, and read or lock the request per the chosen concurrency strategy.
3. Check state, expiration, proposal revision, and relevant case conditions.
4. Verify the reviewer remains eligible in the current context.
5. Check idempotency and prior votes by the same person in the same round.
6. Record the rejection vote with reason code, principal, timestamp, and policy version.
7. Evaluate termination conditions over the valid vote set.
8. If met, transition the request to `REJECTED` and disable the request's ability to grant recovery capability.
9. Update the case per policy, and write required audit and outbox records.
10. Commit and return the response; handle notification delivery in a separate step.

A unique constraint on `(request_id, proposal_revision, reviewer_id)` can enforce one vote per person per round. If the user resends the exact same decision, return the saved result. If they send a conflicting decision, return a conflict per contract; do not overwrite the prior vote.

If policy permits withdrawing or changing a vote before finalization, that must be a separate operation with authorization, history, and outcome re-evaluation. Never allow a direct update statement to erase the trace of an earlier vote.

A conditional state transition might be:

```sql
UPDATE recovery_approval_request
SET state = 'REJECTED',
    terminal_reason_code = :reason_code,
    decided_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :request_id
  AND proposal_revision = :proposal_revision
  AND state = 'PENDING_REVIEW'
  AND version = :expected_version
  AND expires_at > CURRENT_TIMESTAMP;
```

The SQL only illustrates finalizing state; vote sufficiency and all permission checks must occur within an appropriate consistency boundary. Never invoke this statement directly from a user-supplied `reasonCode`.

If exactly one row is not updated, do not proceed with sending a request-rejected notification. The system must inspect the cause: version conflict, expiration, or an already-written terminal state. Writes belonging to the failed operation must roll back unless the contract intentionally persists an independent vote and states so explicitly.

## 10. Concurrent decisions and late operations

Suppose person A approves while person B rejects the same request. Two transactions must not independently observe `PENDING_REVIEW`, write their own terminal outcome, and overwrite each other.

Operations can be serialized by locking the request record or using optimistic concurrency with controlled retries. Any path computing the outcome must rely on versions and vote sets protected by the same strategy.

| Scenario | Handling |
|---|---|
| Rejection finalized first | Late approval flow must not grant recovery capability |
| Approval finalized first | New rejection vote must not overwrite history via normal processing |
| Request already expired | Accept no new votes for that round |
| Request already superseded | Require reviewer to open current revision |
| Same person submits two decisions | Constraints and vote policy dictate conflict response |

When an effective approval already exists and dangerous information surfaces afterward, resolve it through an authorized recovery revocation or security response workflow rather than mutating the state column to `REJECTED` as though approval never happened—preserving prior events and handling cases where capability was already consumed.

Points executing password reset, MFA replacement, or passkey registration must verify recovery capability remains valid. A cache holding an old approval result must not keep granting access after a valid revocation event. For rejections occurring before valid approval, the system must not mint a grant from that request in the first place.

## 11. Terminating request authority without unintended account lockouts

When a request transitions to `REJECTED`, related actions need a clear scope:

- Prevent creating recovery execution capability from the rejected request.
- Prevent stale review invitations from producing valid decisions on the closed request.
- Close sessions or tokens dedicated solely to that recovery round if required by contract.
- Cancel review reminder jobs and suppress obsolete notifications.
- Update the case to continue collection, await appeal, or close per defined policy.

Never use email or `accountId` as a broad predicate to revoke all active sessions of the account. If an outsider can submit a failing proposal and force the victim to be logged out everywhere, rejection becomes a harassment or denial-of-service tool.

Temporarily locking an account due to evidence of compromise belongs to a separate account-protection workflow. It can be triggered by signals in the case, but requires appropriate conditions and authority; it is not the default consequence of a rejection vote.

If another request granted a recovery capability, determine conflict rules across cases per policy. Never automatically revoke that capability merely because an unrelated proposal was rejected.

## 12. Internal reason codes and external feedback

Reason codes should reflect what was actually established:

| Illustrative code | Meaning | Must not be inferred |
|---|---|---|
| `EVIDENCE_REQUIREMENTS_NOT_MET` | Evidence criteria not satisfied | Do not automatically conclude the requester is fraudulent |
| `REQUESTED_SCOPE_NOT_ALLOWED` | Requested scope not allowed on this route | Do not automatically deny all other recovery routes |
| `VERIFIED_POLICY_RESTRICTION` | Policy restriction established | Do not disclose unnecessary internal details |
| `CONFIRMED_ABUSE` | Abuse concluded from trusted evaluation | Do not use merely because a user complained or contacted repeatedly |

Errors such as expiration or revision mismatch should be recorded under their corresponding events rather than misattributing a business reason to a reviewer.

Feedback to the requester might read:

> Your current recovery proposal has not been approved. We are unable to authorize the requested changes through this request. You may review the next steps provided in the official support channel or submit a review request if eligible. The reference ID is for tracking only; do not share passwords, OTPs, or recovery codes in chat.

Specific wording must fit the final status and the channel's authentication level. Do not say the entire account is "locked" if only the request was rejected. Do not promise that an appeal will certainly overturn the outcome.

Never disclose which reviewer rejected, which partial information matched, anti-fraud thresholds, or registered authentication factors to someone not authorized to know. Using generic wording must also be paired with controls on lookup APIs, response codes, and notification behavior to avoid leaking account state.

## 13. Notifications, auditing, and retries

Recording a vote and finalizing a request are two distinct event types. Event names such as these can be used:

```text
APPROVAL_REJECTION_VOTE_RECORDED
RECOVERY_APPROVAL_REQUEST_REJECTED
```

The first event does not automatically send a final rejection notice to the requester. Only when the request truly terminates does the system send the corresponding notice per policy.

An outbox record for the terminal event can carry request ID, revision, event code, and notification template key. Never push tokens, OTPs, document images, or sensitive notes onto a message bus merely for convenience.

Consumers must deduplicate by event, recipient, and notification type. If email delivery fails, retry sending the existing event; never reopen the request, record another vote, or emit another terminal decision.

Audit trails should suffice to determine:

```text
request_id / proposal_revision
decision_id / decision_type
reviewer_reference / authority_context
reason_code / policy_version
evidence_and_risk_version_references
request_version_before / request_version_after
previous_state / resulting_state
occurred_at / correlation_id
notification_event_reference
```

Vote timestamps and finalization timestamps may differ. Storing them separately prevents misinterpreting the first voter as having unilaterally decided the entire outcome.

Free-form comments need length limits, guidance, and access controls. Never write authentication secrets or copy ID documents into logs. Retention durations and read permissions must match each data type; do not default to keeping everything indefinitely.

## 14. Appeals and re-review

Legitimate users can still be denied due to insufficient evidence or an unsuitable proposal. An appeal route should allow reviewing errors or new evidence without turning into a way to bypass policy.

A re-review should:

1. Link to the prior request and decision.
2. Record the review reason along with permitted supplemental evidence.
3. Determine the revision, policy, and approval route applicable to the new round.
4. Re-check permissions, evidence freshness, and risk.
5. Preserve the prior round's history without deleting votes to fabricate a different result.

You can create a new request or a new round within the same data model. Either way, old votes do not automatically carry over to the new round, and tokens from a rejected round must never be reactivated.

Appeals must not receive preferential approval merely because of contact volume, social standing, or pressure on staff. The system can apply anti-abuse throttling while preserving a support route for mistakes and legitimate accessibility needs.

If no permitted recovery method remains, state current limits honestly. Never promise that a different reviewer will unlock the account using a weaker set of questions.

## 15. End-to-end scenario

Ha loses her last passkey and proposes registering a replacement passkey. Request revision 4 is routed to two reviewers under a policy where one valid rejection vote suffices to terminate while pending.

1. Reviewer A opens the request and views the exact proposal, evidence, and policy version.
2. A determines evidence does not meet requirements. A picks the appropriate reason code without applying a fraud label lacking such a conclusion.
3. The backend checks session, current authority, tenant, revision, and request state.
4. In a transaction, the system records A's vote, evaluates rules, transitions the request to `REJECTED`, and writes audit and outbox records.
5. Reviewer B, looking at an older screen, submits an approval. The backend detects the request is already terminal and issues no passkey registration capability.
6. A experiences a timeout and retries with the same idempotency key. The system returns the stored result without adding a vote or sending another terminal notification.
7. The rejected request does not lock Ha's account, delete passkeys, or revoke Ha's valid sessions on other devices if any exist.
8. Ha receives an appropriate notification and can provide new evidence through an authorized reconsideration path.

If a new round opens, the system creates a fresh review context rather than editing request revision 4 to approved. Recovery capability for the new round is created only after all current conditions are met.

## 16. Common design pitfalls

- **Equating a rejection vote with the final result:** wrong notifications when a multi-reviewer round is still open.
- **Not defining termination precedence:** concurrent approvals and rejections overwrite each other.
- **Trusting permissions from email-send time:** someone whose privileges were revoked can still decide a request.
- **Ignoring revision:** old decisions apply to modified proposals or broader scope.
- **Allowing in-place vote edits without history:** loses accountability for who decided what.
- **Using GET to reject:** link scanners or accidental opens alter state.
- **Locking the entire account on rejection:** turns failed requests into an attack tool against victims.
- **Sending emails before commit:** users receive outcomes that never took effect.
- **Using retries to record extra votes:** creates duplicates and corrupts decision thresholds.
- **Reopening old tokens on successful appeal:** bypasses the scope and expiration of the new review round.

Approval rejection is implemented properly when decisions bind to the right person, authority, revision, and termination rule. Outcomes must be persisted consistently, block recovery capability for the rejected proposal, and preserve boundaries around the underlying account. Notifications and reconsideration steps let users proceed through permitted routes without lowering verification standards.
