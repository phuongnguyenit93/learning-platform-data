# Support approval workflow — Account recovery approval workflow through support

## 1. What does support approval mean?

**Support approval workflow** is a process in which authorized staff review a recovery request, make a decision based on evidence and policy, and let the system grant permission to perform a specific action within defined boundaries.

In an account recovery service, the action may be resetting a password, replacing MFA, allowing new passkey enrollment, or regaining access after losing an authentication device. Each action has a different impact; they should not be bundled into a single generic permission called "recover everything".

A created ticket does not prove the opener is the account owner. An agent marking "checked" is also not evidence by itself. The workflow must determine what was verified, who is allowed to decide, and what the system is permitted to do after that decision.

Three outcomes need to be separated:

| Outcome | Meaning |
| --- | --- |
| Review completed | A person or component has completed the review step |
| Support approval recorded | A valid approval decision is stored for a specific scope |
| Recovery action completed | The protected action has actually finished |

Approval does not automatically change passwords, delete MFA, or issue a full login session. It is an input condition for a controlled execution step.

[OWASP Multifactor Authentication Cheat Sheet — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa) mentions contacting support with a strict identity verification process. Having staff involved does not automatically make a recovery method secure; the workflow's controls determine that.

## 2. Role separation and permission boundaries

An illustrative model may have the following roles:

| Role | Responsibility | Limit |
| --- | --- | --- |
| Intake agent | Intake case, guide valid steps, check record completeness | Do not mark evidence as met merely because the requester provided it |
| Evidence verifier | Evaluate evidence using approved methods | Do not expand action scope on their own |
| Approver | Approve or reject cases within review authority | Do not perform arbitrary changes via admin tools |
| Recovery executor | Execute still-valid action authority | Do not skip checks because the ticket carries an `APPROVED` label |
| Policy administrator | Manage policies and staff permissions | Do not implicitly hold authority to recover arbitrary accounts |
| Security reviewer | Handle takeover indicators or authorized exceptions | Do not use an emergency label to erase verification conditions |

One person may hold multiple roles if policy permits, but the system must check separation-of-duties conflicts. The same person logging in with two accounts does not create two independent approvers.

Permissions must be checked by action type, tenant, account group, risk level, and case state. Permission to open a ticket does not mean permission to view the entire record or approve an MFA change.

Checks must reside on the server. Hiding the Approve button in the UI does not prevent a direct API call. Roles or tenants sent by the browser must not be trusted as authoritative sources of permission.

## 3. Binding requests to an explicit action scope

Before review, the system must know the exact subject and proposed impact.

A review record may contain:

- Server-determined account and tenant.
- Related recovery request.
- Purpose: such as `RESET_PASSWORD` or `REBIND_MFA`.
- Permitted changes and out-of-scope changes.
- Appropriately established continuation channel or context.
- Evidence set and check results.
- Account security context version.
- Applicable policy and case expiration.

For example, approving MFA re-enrollment does not automatically permit changing the security email. If the requester adds an email-change request while waiting, that is a material change requiring handling as a new scope or new review version.

A newly declared email for communication is also not implicitly a destination for receiving recovery authority. If authority is sent to an address chosen by the requester without corresponding controls, the requester can control where the authority arrives even if the initial case was reviewed properly.

Approval must bind to a versioned **review snapshot**: the set of facts the approver actually viewed. A snapshot does not necessarily contain copies of every document; it can hold controlled references alongside verification results.

A digest of the snapshot can help detect data modification, but does not replace permission checks or evidence quality. Hashing an invalid record does not make it valid.

## 4. Collecting and checking evidence

The support flow must guide users to product-supported methods. Do not ask them to send passwords, backup codes, or OTPs to staff over chat, email, or phone calls. If a code-entry step exists, the user enters it in the official interface of the corresponding verification mechanism.

Public information, contents of an old email, or screenshots do not by themselves prove account ownership. An attacker may know names, workplaces, phone numbers, or correspondence history.

Evidence must be evaluated against specific questions:

1. Is this method permitted by policy for that account type and action?
2. Is the evidence source trustworthy and properly checked?
3. How does the evidence bind the requester to the exact existing account?
4. Is the result still valid, revoked, or showing signs of abuse?
5. Are there unmet additional conditions?

[NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery) distinguishes recovery methods from repeating identity verification for accounts with an appropriate existing identity binding. Presenting a new ID document should not be treated as sufficient to prove ownership of an account not originally bound to that identity.

Check results should be structured, such as `VERIFIED`, `REJECTED`, `INCONCLUSIVE`, or `EXPIRED` per contract. `INCONCLUSIVE` is not `VERIFIED`. An agent writing a note "looks right" must not turn a machine or workflow result into a pass.

Sensitive records should be kept in a dedicated evidence store with separate permissions and retention limits. Tickets and operational logs only need viewable references or conclusions, without copying full documents.

## 5. Workflow states and transition conditions

An illustrative flow:

~~~mermaid
flowchart TD
    A[RECEIVED] --> B[WAITING_EVIDENCE]
    B --> C[REVIEWABLE]
    C --> D[PENDING_APPROVAL]
    D --> E[APPROVED]
    E --> F[Check grant conditions]
    F --> G[GRANT_ISSUED]
    G --> H[Check authority at execution step]
    H --> I[ACTION_COMPLETED]
    D --> J[REJECTED]
    D --> B
    E --> K[REVIEW_REQUIRED]
    K --> C
~~~

The diagram shows the main path. Cancellation, expiration, and incident states must be defined for appropriate steps.

| State transition | Illustrative condition |
| --- | --- |
| `WAITING_EVIDENCE` → `REVIEWABLE` | Sufficient inputs to review under contract, not yet guaranteeing approval |
| `REVIEWABLE` → `PENDING_APPROVAL` | Snapshot version locked and assigned to authorized personnel |
| `PENDING_APPROVAL` → `APPROVED` | Valid decision set satisfies policy for the exact snapshot |
| `APPROVED` → `GRANT_ISSUED` | Conditions remain valid, waiting period if any has ended |
| `GRANT_ISSUED` → `ACTION_COMPLETED` | Authority checked and action finished per execution mechanism |
| `APPROVED` → `REVIEW_REQUIRED` | Material change occurred or conditions became invalid |

Do not let clients send `state = APPROVED` or `requiredApprovals = 0` directly to control the flow. States and transition conditions are server-managed data.

If the requester withdraws the case, the request expires, or takeover signs are detected, unused decisions and grants must be handled per policy. Do not merely relabel the ticket while leaving an old grant usable.

Deadlines for waiting on supplemental records, decision expiration, and execution-grant expiration are distinct quantities. Extending one deadline does not automatically extend the others.

## 6. Approval policy and independence

The required number of approvers must be based on impact, risk model, and organizational capacity; there is no single number fitting all systems.

For example, an internal policy may require two independent people for the support MFA-replacement branch on high-privilege accounts. This is an illustrative choice, not a claim that every case must have two approvers.

A multi-person policy must specify:

- Who is eligible to participate.
- Who cannot self-review a case they created or evidence they verified.
- Which pairs of duties are considered conflicting.
- Decisions must belong to the same snapshot and same scope.
- Whether different permission groups or responsibilities are required.
- How to handle a denial decision when it occurs.
- How permissions revoked after approval are handled.
- Applicability window of each decision.

Two signatures are insufficient if both people merely confirm information from an untrusted source. Multi-person controls reduce certain error and abuse risks; they do not replace evidence quality.

Do not cherry-pick approvals and ignore rejections to meet a count. Policy must define clearly whether a rejection blocks, forces re-review, or follows a resolution process.

If transferring a case to another team, preserve decision history and transfer reasons. Do not create a new ticket to erase traces of prior rejections. Related cases must be discovered internally under proper access controls without exposing account info to the requester.

## 7. Recording decisions as bound facts

An approval decision must reflect not only "who clicked the button" but also "what was approved".

Example data:

~~~json
{
  "decisionId": "56ca3cf3-946f-40c1-9eed-bdb0edf510fa",
  "reviewCaseId": "support-case-42",
  "recoveryRequestId": "recovery-request-91",
  "snapshotVersion": 7,
  "scope": "REBIND_MFA",
  "decision": "APPROVE",
  "approverRef": "operator-18",
  "policyVersion": "support-recovery-policy-v3",
  "accountSecurityContextVersion": 12,
  "evidenceAssessmentRef": "assessment-27",
  "reasonCode": "REQUIRED_EVIDENCE_SATISFIED",
  "decidedAt": "2026-11-24T11:00:00Z",
  "validUntil": "2026-11-24T12:00:00Z"
}
~~~

All IDs and timestamps here are illustrative data. The one-hour validity window is not a general recommendation.

`approverRef`, server timestamp, and applicable permissions must be established from trusted context. The browser must not choose the approver's identity.

Important facts:

- `snapshotVersion` identifies the set of information that was viewed.
- `scope` limits the action.
- `accountSecurityContextVersion` binds the decision to the relevant security context.
- `policyVersion` helps explain the criteria used for review.
- `evidenceAssessmentRef` points to the evaluation result, without containing raw documents.
- `validUntil` limits reusing an old decision.

A dedicated version for security context can be used instead of a version that changes on every unrelated update. A support note does not necessarily invalidate a decision, but changing an auth factor or authority destination can be a material change.

Free-form notes can add explanation without replacing binding fields. They should also not contain secrets or full verification records.

## 8. Preventing duplicate decisions and concurrent changes

An approver may click twice, a browser may retry, or a network request may time out after the server already saved the decision.

The API needs idempotency for the same operation while constraining one person to contribute only the policy-permitted number of decisions on the same snapshot. Two HTTP requests must not turn into two votes from two people.

When two approvers act concurrently:

1. The server verifies both are viewing the same snapshot.
2. Each decision is saved with the proper actor and version.
3. Evaluating the decision set runs under appropriate concurrency control.
4. Transitioning to `APPROVED` happens only when conditions truly pass.
5. Creating execution authority is not duplicated due to two threads both seeing the quota met.

If during review the requester changes the purpose or adds a new contact destination, old decisions do not automatically apply to the new snapshot. Changes affecting permissions must be re-reviewed per policy.

Do not use a boolean `approved` flag on a ticket to skip these issues. That flag fails to represent scope, version, valid vote count, or expiration.

An employee losing permissions or leaving a group while a case waits is also a change policy must handle. Validity of the decision set may need re-evaluation before issuing or exercising authority, rather than checking permissions only on the first click.

## 9. Turning approval into bounded action authority

After `APPROVED`, the system can create a recovery grant allowing the next step. The grant must bind to:

- Account, tenant, and request.
- Specific action.
- Valid case or decision version.
- Appropriately established requester context or continuation channel.
- Expiration.
- Single-use or contract-defined usage limit.
- Revocation and re-check conditions.

A grant should not be general admin authority. Permission to enroll a new factor does not automatically allow viewing account data, changing the security email, or deleting all sessions.

If the grant is represented by a token, generating, storing, delivering, and using the token must have corresponding protections. Staff should not read the token and send it manually over an arbitrary channel.

Do not send a grant by default to a new address provided by the requester. Selecting the authority destination must belong to the verified and approved scope itself.

A restricted recovery session may allow entering a challenge or completing new credential enrollment. It is not a full login session. Only after all flow conditions are satisfied does the subsequent sign-in policy apply.

For passkeys, the user must complete enrolling a new credential via the product's mechanism. Support must not ask the user to send a private key, and approval does not mean the system recovered a lost private key.

## 10. Final checks at execution time

Between approval and execution, the account or case may change. An unused grant may expire, be revoked, or become inappropriate because the account owner self-recovered via another branch.

[OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) covers server-side controls, transaction data binding, and final pre-execution checks. In the support flow, those principles apply to the exact recovery action, not merely to ticket status.

An illustrative transaction when the action and control data reside in the same database:

~~~text
BEGIN

  Lock or apply appropriate concurrency control on account, request, and grant
  Load decision and applicable policy from trusted source
  Verify request is not cancelled, closed, or expired
  Verify grant is valid, unused, and unrevoked
  Verify scope, grantee, and context version
  Verify decision set still meets policy conditions
  Execute the exact permitted action
  Consume grant and update state
  Persist mandatory audit record
  Enqueue notification or follow-up work if needed

COMMIT
~~~

Do not hold database locks across a long network call and assume all systems can roll back together.

If the action spans multiple stores or providers, durable execution models, idempotency, and proper handling of unknown outcomes are required. A timeout does not always mean the action did not happen. Do not reissue a grant or grant another one just to retry from scratch.

Effects such as invalidating old factors, changing credentials, and handling sessions must be explicitly described in the execution scope. Approving an MFA replacement does not decide all session policies on its own; yet the system must not forget session handling when a takeover-scenario policy requires it.

If policy changes after approval, rules must determine whether old decisions remain usable or must be re-reviewed. Do not let clients pick an easier policy version.

## 11. Approver experience must aid correct decisions

The review UI should present what authorized staff need to know:

- Exact action and impact.
- Account, tenant, and appropriate work scope.
- Evidence results along with source and expiration.
- Inconclusive facts.
- Changes compared to the previously viewed snapshot.
- Other decisions and related conflicts.
- Applicable policy and why the system requires extra steps.

Do not just show an Approve button next to a note saying "customer is in a hurry". Time pressure does not prove identity.

For sensitive actions, re-authentication or an appropriate assurance level for staff may be required per policy. A stolen staff session should not be able to approve indefinitely without other controls.

The API must check status, version, and permissions even when the UI already checked. Protections for the staff session request, action origin, and confirmation display must be designed properly, without relying on a hidden form field.

Approvers do not necessarily need to view raw documents if trusted assessment results and references suffice for the task. When viewing details is required, access to open the record must be checked separately and audited.

## 12. Exceptions, emergencies, and failures must have handling paths

Statements like "I'm the director", "I'm at the airport", or "your manager agreed over the phone" are facts to handle per process, not authority to skip verification.

A pre-designed exception process can specify:

- Who has authority to handle it.
- Which conditions still cannot be skipped.
- Acceptable alternative evidence or controls.
- Scope of granted authority.
- Expiration and monitoring requirements.
- How reasons and decisions are recorded.

An emergency label must not automatically set `requiredApprovals` to zero or open an unchecked admin endpoint. Managers must not pass verbal approval via a note and lose decision provenance.

If evidence is lacking, the right outcome may be needing additions, inconclusive, or denied. Do not turn `INCONCLUSIVE` into `APPROVE` just to reduce handling time.

The process also needs clear termination paths: ineligible cases should not sit indefinitely in an unowned queue. The requester needs to know next steps or outcomes within permitted disclosure limits.

A shortage of approvers does not automatically grant one person permission to self-approve. If a fallback mechanism exists, it must belong to policy; otherwise, the system stays waiting or closes under contract rather than bypassing conditions.

## 13. Notifications, audit, and operational metrics

Notifications must tie to exact events:

- Case received.
- Supplemental input needed.
- Decision recorded.
- Continuation authority issued if applicable.
- Action actually completed.
- Request cancelled, expired, or authority revoked.

Do not send "MFA changed successfully" just because an approver approved. Do not send security alerts solely to a newly added, improperly established address.

Notifications of sensitive changes should go to policy-selected channels from trusted sources. The initiator must not alter the alert recipient list on their own to hide activity.

Audit trails must preserve:

- Actual actors for intake, evaluation, approval, and execution.
- Snapshot, scope, policy, and relevant context.
- Approvals, denials, requests for additions, and revocations.
- Reasons for re-review after changes.
- Grant issuance, usage, expiration, or revocation events.
- Confirmed action outcomes.

Do not edit old decisions to look as if the approver saw the new snapshot. If corrections are needed, store an addendum and link it properly.

Metrics can measure wait times, case counts by state, and outcome groups. Do not attach emails, documents, or case IDs as labels. A high approval rate does not by itself prove a good workflow; it may reflect lowered review criteria.

Operational targets must balance support time with maintaining sufficient controls. Do not reward staff solely on closing speed or number of approved cases.

## 14. Operational scenario

Someone reports losing a phone containing MFA and a passkey. They open a case requesting MFA re-enrollment, while providing a new email address to receive results.

Illustrative processing flow:

1. Intake creates the case and guides policy-supported verification methods; the new email does not yet become an authority-receiving channel.
2. Evidence is evaluated and bound to the account via appropriate methods. Insufficient records are not marked `VERIFIED`.
3. Snapshot version 7 is locked for scope `REBIND_MFA`.
4. Policy for this account group requires two independent approvers; both decisions must belong to version 7.
5. While waiting, the requester adds a request to change the security email. The system does not automatically extend the two old decisions to that change.
6. After the scope is processed properly, the system issues only the corresponding action authority, with expiration and continuation context bound.
7. Before execution, the system checks the request, grant, security version, and current conditions.
8. Only upon action completion are completion events, related notifications, and policy-based session handling triggered.
9. If the user already self-recovered via another branch or the request was cancelled before step 7, the old grant cannot proceed to change factors.

Throughout the entire process, keep clear **who has decision authority, what facts the decision rests on, which action it permits, and how long it remains valid**. The support workflow fulfills its protective role only when those constraints continue to be checked at the time of action.