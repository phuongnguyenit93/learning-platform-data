# Insider abuse attacker in account recovery

## 1. Who is an insider abuse attacker?

**An insider abuse attacker is someone who holds legitimate access to part of a system or workflow, yet intentionally misuses that authority to improperly affect account recovery.** This person may be a support agent, operator, contractor, customer organization administrator, or someone able to modify relevant configurations.

In the Recovery Threat Model chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the asset to protect is account control when users lose a password, MFA, passkey, or authentication device. An insider does not necessarily need to know the current password. They can abuse recovery-handling privileges to alter how the account will authenticate in the future.

For example, a support agent is allowed to open cases and record evidence. If that agent can mark "verified" on their own, change the link delivery address to one they control, and then disable MFA, support privileges have become an account takeover path.

The core insight of this threat model is: **being permitted to participate in a workflow does not mean being permitted to decide every outcome of the workflow**.

Three related situations must be distinguished:

| Situation | Nature | Design implication |
| --- | --- | --- |
| Staff intentionally misusing granted privileges | The insider is the attacker | Legitimate privileges that can be misused must be constrained |
| External actor compromising a staff account | External actor operating from a trusted internal position | Many of the same control boundaries must still block impact |
| Staff making an honest mistake | No malicious intent | Scope confirmation, privilege limits, and logs still reduce damage |

Not every mistake should be blamed on malice. However, the system also cannot rely entirely on assuming that because a staff account is legitimate, every request from that account is proper.

## 2. Why is account recovery an attractive target?

Normal login flows check the authentication methods the user enrolled. The recovery flow must handle situations where the user can no longer use part of those methods. This creates an alternate path to re-establish control.

Support staff often possess additional context unavailable to outsiders: which account is having trouble, contact info, handling history, which factors were lost, or review status. If these pieces of information and authority are concentrated in a single role, one person can fabricate a recovery story, confirm that story themselves, and apply the changes.

Characteristics that increase risk include:

- Processes with many manual exceptions for losing both password and MFA.
- A single "reset MFA" button performing more changes than its label suggests.
- Verification evidence consisting only of a note entered by the handler themselves.
- Permission to edit recovery email and permission to issue recovery tokens granted together.
- An internal tool capable of generating a login session on behalf of the user.
- Staff able to disable notifications, alter trails, or close cases before the user notices.

A UI sitting inside an internal network does not by itself guarantee authorization for individual operations. The APIs behind the UI, CLI tools, queued jobs, and operational procedures must all be included in the model.

## 3. Identifying assets, capabilities, and trust boundaries

### 3.1. Assets to protect

In account recovery, the asset is not just the new password:

| Asset | What must be protected |
| --- | --- |
| Binding between account and rightful owner | Do not transfer control to an unauthorized person |
| Passwords, MFA, and passkeys | Only modify factors within approved scope |
| Recovery channels | Do not turn an address entered by the handler into an already-trusted channel |
| Tokens, backup codes, and temporary recovery grants | Do not allow reading, mis-issuing, or reusing |
| Sessions and access tokens | Do not let an adversary retain access after recovery |
| Verification and approval decisions | Do not allow scope modification after approval |
| Logs and notifications | Maintain basis for detection, traceability, and response upon abuse |
| Evidence data | Only appropriately authorized personnel may view and use it |

If a support agent can view plaintext recovery codes in an admin screen, that secret has passed through an actor who has no need to know it. Restricting secret visibility reduces both abuse potential and accidental leakage risk.

### 3.2. Describe specific capabilities, avoid a generic "admin" label

A useful model states exactly what the adversary can do at the start. For example:

```text
Assumed role:
  Tier-1 support agent.

Can:
  View status of assigned cases.
  Create recovery proposals.
  Record references to evidence.
  Propose the type of change to execute.

Must not by default be able to:
  Modify account data directly.
  Self-approve their own proposals.
  Read tokens or backup codes.
  Enroll a passkey for a user.
  Delete audit logs.
```

Separate cases can then evaluate senior support staff, engineers with database access, or two colluding actors. Do not assume an adversary has read-only case permissions in one sentence while describing them modifying any table without explaining the escalation path.

If an adversary simultaneously controls the authentication service, decision data, and log storage, controls residing solely inside those very components have limits. The model must document those limits and identify where genuinely independent controls reside.

### 3.3. Critical boundaries

The following transitions must never occur merely because one staff member clicked a button:

1. From "staff viewed evidence" to "requester has authority over the account."
2. From "proposal created" to "change approved."
3. From "authorized to replace one factor" to "authorized to alter the entire authentication configuration."
4. From "limited recovery session" to "full-access account session."
5. From "revocation requested" to "old access is blocked."

Each boundary needs conditions verified by an authoritative component, rather than relying on assertions from the UI or the requesting role.

## 4. Typical abuse scenarios

| Scenario | How internal authority is misused | Controls to consider |
| --- | --- | --- |
| Fabricating a lost-MFA case | Staff creates a fake request and marks evidence as satisfied | Decisions grounded in verifiable evidence; separate proposer and approver when policy requires |
| Changing the link delivery channel | Changes recovery email and issues link to the new email | Dedicated workflow for channel changes; do not inherit trust from the old channel |
| Lowering verification requirements | Uses "urgent customer" excuse to skip mandatory steps | Scoped, time-bounded exceptions with dedicated authority; backend enforces limits |
| Expanding approved scope | Case approved for password reset, yet API also deletes MFA | Bind decision to specific action set; reject out-of-scope fields |
| Enrolling adversary's factor | Handler uses support session to add a passkey they control | Do not turn support authority into enrollment authority; bind setup step to permitted recovery context |
| Preserving old access paths | Changes user's factors while leaving adversary's session intact | Revoke per scenario and verify enforcement at access checkpoints |
| Concealing changes | Disables notifications or alters logs after completion | Separate privileges for config edits, notification delivery, and log management; independent monitoring |
| Misusing customer admin accounts | An organization's admin interferes with accounts outside managed scope | Server-side checks on organization, management relationship, account type, and delegated scope |

These scenarios can be chained. A dangerous sequence is: editing contact channel, issuing token to new channel, disabling MFA, then creating a new session. Inspecting each API in isolation can make each action appear valid while overall account control has been transferred.

### 4.1. Information known to insiders does not become proof of identity

A staff member can view account creation date, billing history, or contact details. If that very data is used as verification questions, the staff member already knows the answers.

Therefore, "caller knows details in the profile" should not suffice to bypass a recovery policy requiring stronger evidence. Static data, easily gathered data, and information readable by support staff do not prove control by the requester.

Verification methods must fit the product's account type and identity model. An account never tied to a legal identity cannot suddenly be verified merely by someone sending a document bearing a name matching the display name. Collecting more personal data also does not automatically make decisions more accurate.

### 4.2. Support personnel must not choose secrets on the user's behalf

Staff should not ask users to send OTPs, backup codes, private keys, new passwords, or MFA setup secrets over calls or support notes. Staff can guide the user through completing the step on a trusted interface without seeing the secret.

For passkeys, authorizing recovery must lead to an enrollment flow checked by the server for the right account and context. A request sent from a support tool does not suffice to conclude a new public key belongs to the account owner.

## 5. Designing permissions to limit abuse impact

### 5.1. Separating permissions by action and scope

"Recovery permission" is too broad for meaningful control. It can be split into capabilities such as:

- View assigned cases.
- Intake evidence per workflow.
- Propose password reset.
- Approve replacing a specific MFA factor.
- Approve changing contact channel.
- Execute approved changes.
- View audit logs.
- Manage policies or staff permissions.

Each capability must also be scoped by organization, account tier, sensitivity level, and time. A support agent for organization A must not act on accounts in organization B merely by knowing an account identifier.

The system must decide explicitly who can intervene on internal staff accounts, administrative accounts, or the handler's own account. These targets often require separate controls because impact can extend beyond a single user account.

### 5.2. Least privilege and time-bounded privileges

Elevated privileges can be granted for a specific task, for a needed duration, and bound to a case. When the task ends, privileges must expire at the enforcement point, not merely disappear from the UI.

Temporary privilege grants do not prevent abuse if someone can re-grant privileges to themselves at any time. Consider who grants, who approves, who can edit policy, and who can edit grant audit trails.

Strong authentication for staff lowers the risk of internal account takeover. It does not prove a staff member is acting for a legitimate purpose. Operation authorization checks must still exist after the staff member logs in.

### 5.3. Separation of duties and independent approval

For high-risk operations, policy may require the proposer and approver to be two distinct principals. The server must enforce this via the actor's true identity, not merely display names or two accounts belonging to the same person.

Approvers should be able to see:

- Target account and relevant management relationships.
- Recovery reason and type of lost factor.
- Evidence, check outcomes, and source of those outcomes.
- Exact changes that will be applied.
- Constraints, exceptions, and impact on sessions or contact channels.

A screen showing only an "Approve" button and "verified by colleague" easily turns approval into rubber-stamping.

Two approvers can still collude. Separation of duties increases the conditions required for successful abuse, yet must be paired with scope limits, independent logs, and review of anomalous handler pairs.

## 6. Binding approvals to actual changes

### 6.1. Decisions must carry subject, purpose, and version

A decision permitting a password reset must not be usable to delete MFA or change the recovery email. Approvals should bind to a proposal whose contents cannot be silently altered after approval.

Conceptual example:

```text
proposal_id: recovery-proposal-42
case_id: recovery-case-18
target_account_id: account-73
target_organization_id: organization-9
proposal_version: 3
requested_action: REPLACE_SELECTED_MFA
affected_authenticator_id: authenticator-11
evidence_reference: evidence-result-26
policy_version: recovery-policy-5
requester_actor_id: staff-12
approver_actor_id: staff-31
approval_expires_at: expiration timestamp
```

Field names illustrate semantics only. Do not place raw tokens or sensitive evidence data into records readable by all staff.

If the target account, operation type, affected factor, delivery channel, or other material content changes, the prior decision must be invalidated per policy and re-evaluated. Preserving an "approved" label after editing a proposal is a way to bypass controls.

### 6.2. Enforcement on the server and at time of use

Hiding the "reset MFA" button only tailors the UI to a role; it does not stop someone who can send requests directly to the API. The component applying changes must verify current permissions, case, decision, and request scope.

The following pseudocode illustrates control boundaries only, not a complete implementation:

```text
executeApprovedRecovery(command, staffContext):
    require authenticatedStaff(staffContext)

    begin consistent local transaction:
        proposal = loadProposalWithConcurrencyControl(command.proposalId)
        require currentPermissionForTarget(staffContext, proposal.target)
        decision = loadDecision(proposal.approvalId)

        require proposal.version == decision.approvedProposalVersion
        require proposal.target == decision.target
        require proposal.actions == decision.approvedActions
        require decision.isValidNow()
        require separationOfDutiesSatisfied(proposal, decision)
        require caseStillAllowsExecution(proposal.caseId)
        require noPriorConflictingExecution(proposal.id)

        reserveExecutionOnce(proposal.id)
        persistAuthorizedChangeAndRequiredPendingWork(proposal)
        recordDecisionReferencesWithoutSecrets(proposal, decision)
    commit

    processRequiredPendingWorkWithRetryAndReconciliation()
    markCompletedOnlyWhenRequiredConditionsAreMet()
```

In real implementations, consistency constraints are required so two concurrent requests cannot both pass the "not yet executed" check. If multiple services participate, a local database transaction does not make all remote changes atomic. Remaining work must be durably stored with safe idempotent retries and reconciliation of ambiguous outcomes.

Logs stored in the same database also cannot by themselves resist someone with privileges to edit that database. Local recording supports business consistency, while evidence protection must be addressed separately.

### 6.3. Temporary recovery grants must be narrow

If the workflow issues a recovery token or session, that grant must bind to the right account, purpose, scope, and expiration. A token for replacing MFA should not permit changing the email as well, setting an arbitrary password, and calling every API like a full session.

Single-use grant consumption must be protected against replay and concurrent race conditions. When a user retries the same action due to a network error, the system may return the previously recorded outcome in a controlled manner; that does not mean the token grants an extra modification.

Staff do not need to read raw tokens to assist users. If a handler can pick an arbitrary channel and request sending the token there, token randomness and short lifetimes cannot fix the fact that authority was delivered to the wrong person.

## 7. A controlled workflow for lost MFA

Suppose An loses the phone used for MFA. An still has a policy-accepted backup method. A support agent is allowed to open cases, yet is not allowed to delete MFA or create sessions for An on their own.

```mermaid
flowchart TD
    A[Receive request and open case] --> B[Verify evidence per policy]
    B --> C{Sufficient conditions for proposed change?}
    C -->|Insufficient| D[Maintain limits and route appropriately]
    C -->|Sufficient| E[Create proposal with fixed scope]
    E --> F[Independent approval if required by policy]
    F --> G{Decision still valid and in scope?}
    G -->|No| D
    G -->|Yes| H[Permit new MFA setup step]
    H --> I[User completes setup confirmation]
    I --> J[Handle old factors, sessions, and temporary grants]
    J --> K[Record outcome and send mandatory notifications]
    K --> L{Completion conditions met?}
    L -->|Not yet| M[Track remaining work and reconcile]
    M --> J
    L -->|Met| N[Complete within approved scope]
```

In this flow:

1. Opening a case does not mean evidence passed.
2. Staff recording evidence do not automatically hold authority to approve arbitrary exceptions.
3. A decision to replace MFA does not allow editing the recovery channel.
4. The setup step belongs to a context issued to the user; staff do not choose An's MFA secret.
5. Displaying a QR code does not prove MFA setup is complete; protocol- and policy-compliant confirmation is required.
6. Factors and sessions requiring remediation are determined by the lost-device or suspected-compromise scenario, not by mechanically deleting every backup method.
7. Completing the case does not automatically turn the recovery session into a full-privilege application session.

If An also lost the backup method, the request must go through another policy-permitted verification branch. Pressure to close cases quickly is not evidence to bypass verification requirements.

If the example shifts to a lost passkey, the system must verify the new passkey enrollment outcome for the right account and handle the lost factor according to risk assessment. A public key uploaded by staff must not be assumed to belong to An.

## 8. Emergency exceptions and the risk of turning exceptions into backdoors

Some products require an emergency process when normal channels fail. This can be termed an emergency access or handling mechanism, commonly known as break-glass.

This mechanism must be designed as a controlled special path comprising:

| Component | Questions to answer |
| --- | --- |
| Trigger conditions | Which events justify using the exception, and who confirms the event? |
| Authority | Who can propose, who can approve, and is self-approval disallowed? |
| Scope | What can be done to which accounts, and which operations cannot be expanded into? |
| Expiration | Until when is the privilege valid, and where does it expire? |
| Recording | How are reason, participants, decisions, and outcomes stored? |
| Monitoring | Which independent team or system is notified of usage? |
| Review | Who audits validity and post-handling impacts afterwards? |

A non-empty "reason" field does not prove an exception is justified. Likewise, post-hoc approval aids accountability, yet does not stop an immediate takeover at execution time.

If someone can edit policy to drop approval requirements and then perform recovery, in-app separation of approvers has been bypassed. Policy-editing permissions, role-granting permissions, and deployment permissions also lie within the evaluation scope.

Do not use the "emergency" label to disguise an API that skips all verification. Which guarantees are relaxed, who accepts the risk, and which compensating controls apply must be documented clearly in policy.

## 9. Logging and detecting abuse

### 9.1. Recording who decided what

A useful record should answer: who acted on which account, with what scope, based on which decision, and with what actual outcome.

Reference fields include:

```text
event_id
occurred_at
case_id
proposal_id_and_version
actor_id
effective_role_and_delegation
target_account_id
target_organization_id
requested_action
evidence_result_reference
approval_reference
policy_version
exception_reason_reference
execution_result
session_cleanup_result
notification_result
correlation_id
```

Do not write passwords, OTPs, full tokens, MFA secrets, or full identity documents into standard logs. Use controlled references and separate evidence access privileges from operational metrics viewing.

The trail must capture denied operations, proposal modifications, exception usage, and staff permission changes. Logging only "recovery succeeded" can miss preceding privilege-escalation attempts.

Log storage requires appropriate access controls, tamper detection, and administrative scoping. If the same person can execute recovery and delete the corresponding evidence undetected elsewhere, traceability is weak.

### 9.2. Looking for contextual indicators

Signals worth examining include:

- A staff member exhibiting an unusually high exception rate relative to assigned work.
- Multiple accounts switched to the same contact channel proposed by staff.
- Sequential contact channel change, MFA replacement, and session creation.
- A proposer-approver pair cross-approving at unusual frequency.
- Staff acting on their own account, colleagues' accounts, or privileged accounts.
- Recovery notifications frequently disabled, failing delivery, or redirected in one handler's cases.
- Elevated privileges granted and used for recovery right before expiration.

A single signal does not prove malicious intent. Shift schedules, widespread outages, and teams dedicated to hard cases can shift metrics. Alerts should guide contextual investigation rather than automatically substituting for conclusions about behavior.

Preventive controls at operation time remain necessary. Detecting a takeover hours later is not equivalent to blocking improper authorization upfront.

### 9.3. Notifications aid detection, not substitute for verification

Notifications of security changes should reach appropriate pre-established trusted channels by design. If sent solely to an address just modified by the handling staff member, the account owner may never learn what happened.

Distinguish queued, accepted by delivery service, delivered, and read if the channel provides those states. Receiving no objection does not prove the request is valid.

A "I did not request this change" button can help initiate incident handling. It should not automatically grant anyone holding the link the ability to set a new password or reclaim the account without proper checks.

## 10. When insider abuse is suspected

Response goals are to stop ongoing impact, preserve evidence, and restore control through a trustworthy workflow.

A reference sequence:

1. **Restrict the suspected actor's privileges:** suspend elevated permissions or related staff sessions per incident authority, not merely hide UI tools.
2. **Preserve trails:** retain cases, decisions, grant history, config changes, and event references; restrict access to sensitive data.
3. **Determine impact scope:** identify accounts, recovery tokens, factors, and sessions created or altered by the related action chain.
4. **Block unauthorized access paths:** revoke remaining recovery grants and handle affected factors, sessions, or tokens per investigation findings.
5. **Contact the account owner via trusted channels:** do not rely solely on contact info recently modified during the suspected event.
6. **Re-execute necessary recovery:** use appropriate independent handlers and decisions; note clearly which changes have taken effect and which remain pending.
7. **Remediate the abuse path:** fix exploited permissions, approval scopes, or exception mechanisms, and audit cases with similar characteristics.

Do not automatically restore old secrets as a "rollback": previous passwords, factors, or channels may already be compromised. Never reopen used tokens as a quick case fix.

Blocking tokens must also account for where authority is enforced. Revoking refresh tokens usually prevents issuing new access tokens, yet does not guarantee already-issued access tokens are rejected immediately across every API. If security requires immediate blocking, enforcement mechanisms must satisfy that guarantee.

Conversely, an unverified report should not suffice to disable all of a legitimate owner's valid factors. Response measures must rely on evidence and risk level to avoid turning reporting features into disruption tools.

## 11. Evaluating residual risk and control limitations

| Control | What does it help reduce? | Limitations to remember |
| --- | --- | --- |
| Strong staff authentication | Risk of outsiders using internal accounts | Does not stop legitimate staff intentionally abusing access |
| Role-based access control | Reduces number of permitted actions | Overly broad roles still let one person complete the whole chain |
| Separating proposer and approver | Reduces ability of one person to execute end-to-end | Does not eliminate collusion or rubber-stamp approvals |
| Time-bounded privileges | Narrows the window for potential abuse | Still dangerous if the person can self-regrant or use within the window |
| Random, single-use tokens | Reduces token guessing and replay | Cannot rescue a decision that issued a token to the wrong person |
| Protected logs | Improves detection and traceability | Does not prevent impact if all preceding controls were bypassed |
| User notifications | Improves detection of unauthorized changes | User may have lost contact channels or respond slowly |
| Operation rate limits | Limits bulk abuse | A single compromised privileged account can still cause severe harm |

Risk assessment should weigh adversary capabilities, conditions needed to bypass controls, impact on account types, and detectability. Do not assign low risk merely because few staff hold privileges, or because no incident has yet been recorded.

A practical design may not eliminate every risk from those holding the highest infrastructure privileges. What is necessary is stating assumptions clearly, narrowing privileges, separating critical components where possible, and avoiding guarantees exceeding actual control capability.

## 12. Questions to use when reviewing a recovery design

The questions below help turn the term "insider abuse attacker" into a model that can be discussed and tested:

1. Which internal actor is assumed to have malicious intent, and what initial permissions do they hold?
2. Can they fabricate evidence, self-approve, or expand change scope themselves?
3. Can they change the token delivery channel and then use that channel as trusted evidence?
4. Are customer admin permissions properly scoped to the right organization and account type?
5. Does the backend reject out-of-scope actions, even when called directly?
6. Are prior decisions invalidated when proposal contents change?
7. Can a recovery grant be used concurrently or replayed to cause multiple changes?
8. Who can create, modify, or disable authentication factors and sessions?
9. Who is notified of exception usage, and can the executor delete the trail?
10. If two people collude or a staff account is compromised, what remaining boundaries limit impact?
11. When abuse is detected, can issued grants be identified and blocked?
12. Does a "completed" status reflect actually satisfied safety conditions, or merely a closed support ticket?

A strong threat model connects four elements: the actor's initial privileges, the abuse path, the impact on account control, and the controls enforced at each boundary. In doing so, recovery support fulfills its purpose without becoming an arbitrary account-transfer privilege.
