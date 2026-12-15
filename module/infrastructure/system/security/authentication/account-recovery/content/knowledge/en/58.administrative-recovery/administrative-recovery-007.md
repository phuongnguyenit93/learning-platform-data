# Administrator action review

## 1. Purpose of reviewing administrative actions

In account recovery workflows, administrators may invalidate a lost MFA factor, initiate a passkey re-enrollment step, permit a password reset, or apply session-related changes. These operations help legitimate users regain access, but they can also become an account takeover path if executed incorrectly or abused.

Administrator action review is the examination of administrative actions requested, authorized, and actually executed within a recovery case. Reviewers must reconcile them against management scope, evidence, policy, and approvals valid at the time the action occurred.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, review must span the entire process of regaining access after losing passwords, MFA, passkeys, or authentication devices. It does not stop at asking “which button did the administrator click,” but must determine which account was affected, which secrets or recovery capabilities were issued, what risks remain, and which sessions can still be used.

The desired outcome is an evidence-backed conclusion regarding specific actions and undetermined points, accompanied by remediation steps with accountable owners. A log entry saying “reviewed logs” does not prove a case was thoroughly reviewed.

## 2. Distinguishing approval, review, and investigation

These three activities are related but do not substitute for one another.

| Activity | Primary question | Typical timing | Limits |
|---|---|---|---|
| Action approval | Is this plan permitted to execute given current evidence and conditions? | Before execution if policy requires | Does not prove the system executed the plan accurately |
| Action review | Did what actually happen match the authorized target, scope, and conditions? | During or after processing | Does not itself prove the requester's identity if original evidence is missing |
| Incident investigation | Was there intrusion or abuse, what is the blast radius, and how must it be remediated? | When indicators or findings require escalation | Requires appropriate investigative authority and methodology |

Prior approval does not eliminate the need for post-action review. A valid plan can still be executed incorrectly due to selecting the wrong target account, data changing between two points in time, overly broad granted permissions, or integration flaws with the authentication system.

Conversely, an action being reviewed after occurrence does not retroactively make it valid beforehand. If policy required prior approval and the action executed without approval, the conclusion must accurately record that discrepancy. Do not fabricate a backdated approval to cover the gap.

An anomaly alert alone is also insufficient to conclude an administrator committed fraud. Review must distinguish authorized actions, operator mistakes, technical control defects, missing evidence, and indicators requiring investigation.

## 3. Defining the unit of review and accountable owners

### 3.1. Review by case, without overlooking individual executions

A recovery case is a convenient aggregation point: target account, reason, evidence, plan, approvals, and outcomes. However, a single case may involve multiple attempts, repeated actions, or plan revisions.

Therefore, reviewers need visibility into both the case timeline and each individual execution. For example, three API calls to issue a token do not necessarily mean three successful issuances; nor can one assume they represent a single issuance simply because the UI displays one request.

Each execution should have a stable identifier linking retries and actual outcomes. If an attempt times out, verify at the executor rather than assuming the mutation did not occur.

### 3.2. Separating the actor from the reviewer when independence is needed

An operator can add explanations or documentation to their own case. For actions requiring independent review, that person should not issue the final conclusion that their own operation was appropriate.

Reviewers need sufficient permissions to view relevant evidence, but do not necessarily need permissions to alter credentials or create sessions for the target account. Review-reading permissions and recovery-execution permissions are separate rights.

If a reviewer has a conflict of interest, directly participated in the action, or lacks management scope over the relevant tenant, the case must be reassigned per policy. Adding another signature does not create independence if both accounts are controlled by the same person.

### 3.3. Assigning owners to findings

Each finding needs an accountable owner, priority level, required remediation, and closure verification criteria. Do not close a review simply because a notification was sent to another team without identifying who accepted ownership and what outcome must be reached.

## 4. Data sources for reconstructing actions

Reliable review requires cross-checking multiple data layers rather than relying solely on the operator's free-form notes.

| Source | What can be verified | What must not be inferred automatically |
|---|---|---|
| Request case | Target account, stated reason, processing timeline | That the requester is definitely the account owner |
| Evidence check outcomes | Which evidence was evaluated under which policy | That evidence stays valid forever or suffices for other actions |
| Plan and approvals | Which specific actions were permitted, version, and expiration | That every actual change stayed within approval |
| Policy decision events | How the operator's permissions were evaluated at check time | That the action definitely succeeded |
| Execution service logs | Command received, processing status, errors, and operation IDs | That state across all dependent systems synchronized fully |
| Credential management state or history | Which factors were invalidated, enrolled, and which sessions revoked | Who currently holds the new factor without binding evidence |
| Recovery capability usage events | For which step the token or restricted grant was consumed | That the user is legitimate solely because the token matched |
| Notification delivery outcomes | Notice was generated, sent, or accepted by provider | That the account owner read, understood, or consented to the change |

Sources must be correlated using case identifiers, stable account identifiers, tenants, plans, and executions. Do not join solely on display names or email addresses because those values can change or collide across scopes.

When an application account uses an identity from an external provider, local logs may only record calling that provider's API. Without corresponding confirmation results, explicitly document the observation boundary rather than concluding the external credential changed properly.

## 5. What should audit events describe?

An action event should distinguish the initiator, approvers, execution service, and effective subject. If a service runs under a technical account, logging only the service name loses track of the administrator who requested the action.

Minimal event example:

```json
{
  "eventId": "evt-9851",
  "eventType": "RECOVERY_ACTION_EXECUTED",
  "caseId": "rec-274",
  "caseRevision": 5,
  "executionId": "exec-620",
  "correlationId": "corr-902",
  "tenantId": "tenant-A",
  "targetIdentityId": "identity-482",
  "initiatorIdentityId": "operator-31",
  "executorService": "recovery-executor",
  "approvalId": "approval-77",
  "policyVersion": "recovery-policy-12",
  "action": "INVALIDATE_LOST_FACTOR",
  "targetFactorId": "factor-19",
  "outcome": "CONFIRMED",
  "occurredAt": "2026-11-24T02:10:20Z",
  "recordedAt": "2026-11-24T02:10:21Z"
}
```

This example contains no tokens, passwords, OTP codes, private keys, or identity document copies. Identifiers still remain data requiring protection under appropriate access and retention policies.

`occurredAt` reflects the timestamp reported by the event source; `recordedAt` reflects when the system recorded it. Delivery delays or clock skew can make receipt order differ from business order. When determining whether an approval existed prior to execution, also cross-check state versions and authoritative history rather than sorting by a single timestamp column alone.

Outcomes must be specific enough to distinguish requested, in progress, confirmed success, failed, and unknown outcome. Do not lump every non-error UI response into “recovered successfully.”

## 6. Reconciling actions against authorized scope

Reviewers need to verify alignment of targets, actions, and conditions, rather than merely finding an approval record carrying the same case number.

### 6.1. Correct operator and management domain

Determine whether the initiator held permission for the target account at the time of the action. An administrator holding permissions today does not prove they held permissions at execution time. Likewise, later permission revocation does not by itself prove an earlier action was unauthorized.

In multi-tenant systems, reconcile the domain holding authority over credentials. Tenant A membership management permissions do not implicitly allow modifying a global identity used across both tenant A and tenant B.

### 6.2. Correct account, factor, and action

If the approved plan invalidated `factor-19`, invalidating `factor-20` is a discrepancy even if both belong to the same account. If approval only permitted MFA re-enrollment, changing the recovery email is a separate action requiring separate evaluation.

Inspect secondary actions automatically triggered by the system as well. One support button may call multiple services, modifying credentials, sessions, and contact channels. Review scope should cover those actual effects, not just the button label.

### 6.3. Correct evidence and approvals

Verify that accepted evidence applied to the exact subject, request type, and plan version. Evidence used to open a case may not be sufficient to change recovery channels or affect privileged accounts.

When independent approval is required, reconcile the approver, approval scope, expiration, and plan version. Expired approvals or approvals granted for an older plan must not be treated as authorizing subsequent changes.

### 6.4. Correct execution conditions

Confirm that mandatory conditions such as administrator re-authentication, case status, risk limits, or waiting periods were evaluated at the proper time. If the account was elevated to a privileged account after approval but prior to execution, the system needed to apply the corresponding current policy.

A single “policy allow” result is insufficient if the actual action used a target or parameters different from what was checked. Audit data must allow linking policy decisions to the exact execution.

## 7. Reviewing recovery outcomes and remaining access

A compliant action can still leave states requiring remediation. Therefore, post-intervention outcomes must be inspected, especially for credentials and sessions.

Key questions include:

- Was the lost factor actually invalidated at the authoritative store?
- Did the issued recovery capability match the exact account, purpose, expiration, and single-use constraint?
- Was a local sign-in path added that bypasses an external identity provider?
- Was the newly enrolled factor bound to a valid recovery step?
- To what extent were sessions or refresh tokens within revocation scope actually processed?
- Was the recovery session used to access data or alter permissions beyond its purpose?
- Were mandatory notifications sent per policy, and are there errors requiring handling?

Recovery secrets do not need to be copied into the review system to answer these questions. Token or grant identifiers, purpose details, issuance timestamps, expirations, consumption, and processing outcomes can be used.

In distributed systems, revocation may take time to propagate. Conclusions should reflect actual visibility: revocation request recorded, confirmed at the authoritative source, or parts still unreconciled. Do not record “all sessions blocked” when only a revocation command was dispatched.

Current state shows only what exists right now. If a factor was added and later deleted before the review, a current snapshot might not show the window during which that factor was active. Evaluating that period requires appropriate event history.

## 8. Missing logs are a finding to handle

Not finding an execution event can have several causes: the operation never ran, logs have not arrived, a service lost connectivity, data was deleted, or an execution path emitted no logs. Do not pick a convenient explanation and close the case.

At least the following situations must be distinguished:

| Observed situation | Appropriate conclusion at review time | Next step |
|---|---|---|
| Request exists without outcome, still within valid wait window | Pending reconciliation | Monitor until deadline and query the execution source |
| Reconciliation window expired without sufficient evidence | Outcome undetermined | Open missing-trail finding, verify state at source |
| Credential authority confirms change but mandatory audit event is missing | Change occurred with audit-control discrepancy | Assess impact, restore observability, and escalate appropriately |
| Event claims success while source state contradicts it | Inconsistent data | Reconcile versions, latency, history, and integration errors |

By design, durable recording of execution intent alongside internal state transitions can be paired with emitting events via an outbox. However, a local transaction does not automatically make calls to an external identity provider atomic. Operation identifiers, duplicate handling, and reconciliation of external outcomes are still needed.

Review can only rely on data that still exists and is trustworthy to some degree. Tamper-resistant logs increase confidence, but they do not prove every action was logged or that initial contents were always accurate.

## 9. Anomaly signals and how to interpret them

Certain behavioral patterns warrant prioritized examination:

- An operator recovering many accounts in a short period, especially multiple privileged accounts.
- The same requester appearing across multiple cases with different target accounts.
- Changing a contact channel and immediately issuing a recovery capability to that new channel.
- Actions falling outside the tenants normally managed by the operator.
- Proposer and approver pairs repeating unusually often or self-approving across different accounts.
- Recovery tokens consumed multiple times, used off-purpose, or multiple grants remaining active outside the plan.
- Using emergency permissions without corresponding trigger events and explanations.

These signals help prioritize rather than serving as automatic verdicts. High volume may stem from a widespread outage; off-hours activity may align with shifts. Reviewers must inspect context and cross-check evidence.

Conversely, the absence of anomaly signals does not prove a case is valid. A single operation during business hours can still cause account takeover if applied to the wrong target account or without evidence.

Detection thresholds should reflect scale, account types, and operational characteristics. There is no single fixed number suitable for every organization. Track false alerts, discovered misses, and the possibility of operators shifting behavior to evade naive rules.

## 10. Classifying outcomes and managing findings

An outcome model can separate evaluating the action from tracking remediation progress on findings.

### 10.1. Action conclusions

| Conclusion | Meaning |
|---|---|
| Consistent with reconciled evidence | Sufficient data and no discrepancies found within stated review scope |
| Confirmed discrepancy | A condition, scope, or outcome was identified as non-compliant |
| Insufficient data to conclude | Missing or conflicting evidence prevents confirmation |
| Requires investigation escalation | Indicators warrant handling under investigation or incident response workflows |

“Consistent” must be accompanied by the scope and timestamp of evaluation. It does not mean the reviewer guarantees all risks have vanished or all future actions are safe.

Permitted exceptions require documentation of who authorized them, conditions, expiration, and compensating controls. A plausible post-incident explanation does not turn a policy-violating action into a pre-authorized exception.

### 10.2. Finding remediation progress

A finding may move through states: newly recorded, acknowledged, remediating, pending verification, and closed. The “confirmed discrepancy” conclusion remains preserved even after subsequent remediation finishes.

Do not rewrite history to “no issues” simply because a bug was fixed. Preserving the initial conclusion enables root-cause analysis, recurrence detection, and control effectiveness evaluation.

## 11. Remediating by impact, not by impulse

When a discrepancy is discovered, the first step is determining current risk and remediation authority. Reviewers can propose or route requests; case-reading permission does not itself authorize modifying accounts.

Examples of remediation directions:

| Finding | Action to consider per policy |
|---|---|
| Recovery grant issued to wrong recipient and still valid | Revoke grant, verify whether consumed, assess resulting changes |
| New factor added outside plan | Check provenance, restrict or invalidate when authorized, re-verify subject |
| Sessions within mandatory revocation scope still active | Execute missing revocation and verify actual effective coverage |
| Credential mutation occurred without mandatory logs | Preserve remaining data, reconcile sources, and fix logging defects |
| Administrator crossed tenants or self-approved improperly | Escalate to investigation and evaluate restricting operator privileges per authority |

Do not automatically bulk-lock accounts solely because a statistical signal fired. Restrictive measures can cause major disruption and must be proportionate to evidence, impact, and response policy.

Credential remediation is rarely a simple undo. If an attacker already read data or created another access path, deleting the newly added factor does not erase prior impact. Access timeframes, spawned sessions, and related actions must also be examined.

Do not restore an old credential already deemed lost or compromised solely to return the account to its pre-incident state. A new controlled recovery workflow is usually necessary rather than blindly “undoing.”

## 12. Practical review workflow

```mermaid
flowchart TD
    A[Select case and define review scope] --> B[Gather plans, approvals, and executions]
    B --> C[Reconcile authoritative sources and change history]
    C --> D{Sufficient data to evaluate?}
    D -->|Not yet| E[Log gap, assign verifier and deadline]
    E --> C
    D -->|Sufficient| F[Compare actual actions with permitted conditions]
    F --> G{Discrepancy or investigation indicator?}
    G -->|Yes| H[Open finding and route to authoritative handler]
    H --> I[Verify remediation achieved outcome]
    G -->|No| J[Record conclusion with scope and evidence]
    I --> J
    J --> K[Close review round, retain history and open items]
```

In practice, a review round may conclude with insufficient data or investigation escalation while findings remain open. Not every case needs to be forced into one generic state; what matters is that unresolved items have owners and are not misrepresented as passing.

The review record should state the target account, examined execution IDs, timeframe, evidence sources, referenced policy, conclusion, unverified portions, and linked findings. Do not copy full sensitive data into the review record when referencing a protected evidence store suffices.

## 13. Example: scope overrun during MFA loss support

Minh lost the MFA phone for account `identity-482` in tenant A. Plan revision 5 was approved for two tasks: invalidate `factor-19` and issue a grant solely permitting MFA re-enrollment. The plan did not permit changing the recovery email.

During review, the specialist observes three groups of events:

1. `factor-19` was invalidated on the exact account and approved execution.
2. The MFA re-enrollment grant was issued, consumed once, and resulted in adding a new factor.
3. The recovery email was changed afterward in the same case without a new plan or corresponding approval basis.

The first two groups matching the approved action set do not make the third group valid. The reviewer opens a separate finding for an out-of-scope recovery channel change and checks whether the new channel was used to issue additional recovery capabilities.

Suppose the notification event for the email change shows provider acceptance. That does not prove Minh read or approved the change. Nor can the requester reading back a code sent to the new email be used to prove they originally owned the account.

If the operator explains that Minh additionally requested it by phone, that explanation is saved as supplementary context. The reviewer must still evaluate channel-change policy, subject evidence, and authority for that action. Do not edit the old plan to make it look as if it included the request from the start.

Once the authoritative party handles the new channel and related grants, the verifier checks actual outcomes before closing the finding if conditions are met. History still shows that an out-of-scope action occurred and how it was remediated.

## 14. Sampling reviews and tracking effectiveness

An organization can combine mandatory reviews for high-impact actions, risk-signal-driven reviews, and sampling of routine cases. Policy must state which categories require full review and which are sampled.

Reviewing only alerted cases misses discrepancies lacking detection rules. Sampling only succeeded cases can also miss failed attempts that reveal permission probing or support-tool abuse.

Useful metrics include the percentage of actions with complete mandatory trails, overdue findings, time from execution to review, rate of missing reconciliation data, and recurring discrepancies by root cause. When reporting percentages, explicitly define whether the denominator is actions, cases, or executions, and which scope was observed.

Do not use closed-case counts as the sole metric. That can incentivize hasty conclusions while data is missing. A strong review program produces actionable findings, clarifies evidence boundaries, and helps fix recurring weaknesses in the workflow.

## 15. Key takeaways

Administrator action review means reconciling what actually occurred against what was authorized, based on linkable evidence and authoritative sources. Operator permissions, requester evidence, plan approvals, and execution outcomes must be examined separately and then joined into a consistent chain.

Missing data must be recorded as a gap to resolve; anomalies must be viewed in context; confirmed discrepancies need accountable owners and remediation verification criteria. None of those elements should be replaced by a “reviewed” checkbox.

For account recovery, conclusions must also examine new credentials, single-use recovery capabilities, and active sessions. A user being able to sign back in is a functional outcome; proving the account returned to an appropriate state of control must be demonstrated by corresponding changes and evidence.
