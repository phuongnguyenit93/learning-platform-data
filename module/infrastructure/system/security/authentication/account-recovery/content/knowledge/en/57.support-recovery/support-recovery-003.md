# Support agent boundaries — Authority boundaries of support agents in account recovery

## 1. Why is customer support a security boundary?

When losing a password, MFA, passkey, or authentication device, users may no longer be able to get through the normal sign-in flow. Support staff need to help them find an appropriate recovery option, but can also become the target of someone trying to take over an account.

A caller who knows a name, title, recent transaction, or old ticket number is not necessarily the account owner. Likewise, an agent logged into the support system does not necessarily have authority to change MFA for every account.

**Support agent boundaries** are the limits on viewable data, permitted actions, decision conditions, and escalation responsibilities for support staff. In this article, a support agent refers to a human support representative.

The design goal is to enable assisting users while maintaining key invariants:

- No security changes based solely on a contact's narrative or pressure.
- Every operational permission is bound to the exact tenant, account, case, and purpose.
- Identity evidence and authorization decisions are checked by an approved process.
- Sensitive actions have explicit scope, expiration, and clear accountability.
- Staff do not need to know authentication secrets to assist with recovery.
- Lack of evidence is not solved by lowering verification requirements ad hoc.

A boundary that exists only in documentation without backend enforcement will not suffice to protect accounts.

## 2. Separating three frequently confused questions

### 2.1. Who is operating in the support system?

This is the identity of the employee or internal service. The system must know the operator, role, login session, granted permissions, and assigned scope.

Staff authentication only answers who is using the tool. It does not prove the caller on the phone is the account owner.

### 2.2. Does the requester have sufficient grounds to recover the account?

This is the question about the claimant—the person requesting to regain access.

Grounds may come from an established recovery method, a usable authenticator, a recovery code, or an identity proofing process applied in the proper context. Persuasiveness in conversation does not replace this check.

A newly provided identity document also does not automatically prove rights to an account that only ever held a pseudonym and was never bound to that legal identity.

### 2.3. Who has the authority to permit and execute the specific change?

This is the question about authorization.

Even when evidence meets requirements, an intake agent is not necessarily permitted to approve replacing a passkey or disabling MFA. Authority may belong to a separate team or be decided by the system based on policy.

OWASP distinguishes authentication from authorization, recommending least privilege, default deny, and per-request permission checks. These principles must apply to support tools as well. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 3. Defining permissions by action, not just by title

A broad role like `SUPPORT_ADMIN` easily becomes overly permissive. Specific capabilities and their accompanying conditions should be described instead.

| Group or role | Scope that may be granted | Limits to maintain |
| --- | --- | --- |
| Intake agent | Create case, explain flow, view masked status | Do not self-record "verified" from a conversation |
| Dedicated verification team | Process evidence under assigned workflow | Do not edit credentials directly to finish a case |
| Approver | Approve the exact plan within authority | Do not approve all future changes to the account |
| Recovery service | Execute a valid, unexpired plan | Do not accept arbitrary commands just because they come from an internal network |
| Incident response team | Restrict permissions or revoke under incident process | Do not implicitly have rights to read all secrets or user data |
| Audit reviewer | View operational evidence per permissions | Do not use audit read access to perform recovery |

This is an illustrative role model. A smaller organization may have fewer groups, but still needs separation of duties and independent controls commensurate with risk.

For high-impact changes, a different preparer and approver may be required. Two accounts belonging to the same person do not create independence. Role separation also provides no benefit if the approver just clicks approve without reviewing the actual evidence and plan.

Do not force every case through the same number of people under an arbitrary rule. Policy must identify scenarios requiring extra controls, such as privileged accounts, replacing all authentication methods, or indicators of takeover.

## 4. What can staff see and what do they not need to know?

Tools should display enough to assist the right case without creating a vault of authentication secrets for staff.

### Data that may need to be displayed

- Case ID and workflow status.
- Account reference within the permitted tenant.
- Masked contact methods.
- Registered authenticator types, if needed for the support step.
- Evidence check results and result expiration.
- Change plan, version, and scope awaiting approval.
- Standardized denial or referral reasons.
- Timeline of relevant actions within granted scope.

### Data that staff should not request or copy

- Current or new passwords.
- Active OTPs.
- Unused recovery codes.
- TOTP seeds and authenticator enrollment QR codes.
- Passkey private keys or secrets.
- Cookies, session tokens, or access tokens.
- Recovery links containing bearer tokens.

Users enter recovery codes or OTPs at the official endpoint designed for verification. Staff can see the check result when permitted, rather than reading codes and entering them on the user's behalf.

If a secret is mistakenly sent in chat, a ticket, or a recorded call, handle it under a secret-exposure procedure: restrict access, protect or purge copies per policy, and invalidate affected privileges when appropriate. Do not continue treating an exposed code as if only the account owner knows it.

Identity proofing documents, if needed, must be collected via a dedicated channel with appropriate access controls and retention limits. Do not require all customers to email ID documents simply because it is convenient for staff.

## 5. Permission scope must bind to the case being handled

Support permissions should depend on both the operator's attributes and their relationship to the case.

An authorization decision may simultaneously require:

```text
staff member is active
AND staff session meets authentication requirements
AND capability matches the action
AND tenant is within granted scope
AND case is validly assigned
AND case is in a state permitting the action
AND target account matches the case
AND evidence is still valid
AND plan has not been modified or expired
AND independent approval exists if policy requires
```

Knowing a case ID does not create permission to read the case. An `accountId` field in a browser request must also not dictate the target account. The backend must check the relationship between case, tenant, and account.

For example, an agent permitted to prepare an MFA replacement for account A in case C does not mean they can:

- Switch to account B by changing the ID in the URL.
- View documents belonging to a different case.
- Change the recovery email first to send codes to a new address.
- Create a full login session on the user's behalf.
- Remove all authenticators instead of only the approved device.

Internal APIs, batch jobs, and command-line tools must enforce those same conditions. Hiding a button in the UI does not protect an endpoint that still allows the action.

## 6. Support workflow with explicit boundaries

An illustrative workflow:

```mermaid
flowchart TD
    A[Intake request] --> B[Classify loss of access]
    B --> C[Select approved recovery branch]
    C --> D[Collect and check evidence via proper channel]
    D --> E{Meets conditions?}
    E -->|Insufficient yet| F[Guide supplementation or escalate to authorized group]
    E -->|Not met| G[Deny with reason and save result]
    E -->|Met| H[Prepare scoped plan]
    H --> I[Approve by risk level]
    I --> J[Service re-checks and executes]
    J --> K[Notify, control sessions, and close case]
```

### Intake and classification

Clarify whether the user lost a password, one device, or all authentication methods. These cases may require different branches.

If the old authenticator is no longer available, do not require the user to complete an impossible step and then use an undocumented "manual exception". Switch to the approved recovery option for that situation.

### Checking evidence

Staff must not invent a set of questions simply because the customer cannot complete a standard step. Information obtainable from social media, leaked invoices, or old emails must be evaluated within its proper limits.

NIST allows application-specific recovery methods when risk-assessed and documented as a process. This does not mean each agent can pick a different method for each call. See [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery).

### Preparation and approval

Staff authorized to prepare only describe the exact change needed. Approval binds to that plan, not an indefinite "trusted customer" label.

### Execution and closing the case

The recovery service re-checks conditions at the time of change. Closing a support ticket must not automatically count as proof that recovery committed successfully.

If execution has an undetermined outcome, the case must reflect that reconciliation is required. Do not let staff resend commands repeatedly just to flip the ticket status to completed.

## 7. Approving a specific and time-bounded plan

A change plan needs enough detail so it cannot be expanded after approval.

```json
{
  "caseId": "case-203",
  "tenantId": "tenant-demo",
  "accountRef": "account-42",
  "planId": "plan-8",
  "planVersion": 3,
  "purpose": "REPLACE_LOST_MFA",
  "targetAuthenticatorRef": "authenticator-old-5",
  "approvedActions": [
    "REVOKE_TARGET_AUTHENTICATOR",
    "ALLOW_SCOPED_ENROLLMENT"
  ],
  "evidenceDecisionRef": "proof-decision-61",
  "policyVersion": "support-recovery-policy-4",
  "expectedAccountSecurityVersion": 17,
  "expiresAt": "2026-11-24T04:00:00Z",
  "requiresIndependentApproval": true
}
```

The example only represents an internal plan. It is not a recovery token and must not be used on its own as a bearer grant.

Conditions to uphold:

- Changing account, purpose, target authenticator, or action set invalidates prior approval.
- Upon expiration, re-evaluation under policy is required; do not allow staff to edit timestamps directly.
- Account security changes after approval may render old evidence no longer suitable.
- Verification results must bind to the exact case, account, and required assurance level.
- Do not use one approval to grant multiple unrelated permissions outside the plan.

For instance, approval to replace a lost TOTP device does not mean changing the recovery email, removing an active passkey, or granting new admin privileges.

The plan may reference a verified new registration object. Binding a new passkey or device must pass through the appropriate registration protocol rather than an agent copying a value from a ticket into the database.

## 8. How does the backend enforce boundaries?

The following pseudocode illustrates submitting an approved plan to the recovery service:

```text
submitApprovedPlan(staffSession, caseId, planId, expectedPlanVersion):
    staff = authenticateStaff(staffSession)

    require staff.isActive
    require staff.sessionMeetsRequiredAssurance
    require staff.hasCapability("SUBMIT_APPROVED_RECOVERY_PLAN")

    transaction:
        case = lockSupportCase(caseId)
        plan = lockRecoveryPlan(planId)

        require staff.mayWorkOn(case)
        require staff.tenantScopeContains(case.tenantId)
        require plan.belongsTo(case)
        require plan.version == expectedPlanVersion
        require plan.state == APPROVED
        require plan.approvalIsValidNow()
        require plan.evidenceDecisionIsStillValid()
        require plan.accountBindingIsUnchanged()

        if plan.requiresIndependentApproval:
            require plan.approverIsIndependentOfPreparer()
            require plan.approverAuthorityIsStillValid()

        require noConflictingExecutionExists(plan)

        enqueueRecoveryCommandOnce(
            planId = plan.id,
            planVersion = plan.version,
            initiatedBy = staff.id
        )

        appendAuditEvent(
            actor = staff.id,
            action = "SUBMIT_APPROVED_RECOVERY_PLAN",
            caseId = case.id,
            planId = plan.id,
            result = "QUEUED"
        )

    return operationReceipt
```

The executing service must still re-check the plan, account, and security version at commit time. A command valid when queued is not guaranteed to remain valid after waiting.

Staff submitting a command must not pick an arbitrary service account to borrow privileges. Identities of the initiator, approver, and executing service must be preserved separately in audit logs.

If temporary privileges are needed, they should be restricted by action, case, tenant, and duration. An "handling incident" label should not unlock permission to change credentials for every customer.

In particular, support does not need arbitrary SQL access to edit `mfa_enabled`, delete authenticators, or mint sessions. Such direct modification paths can bypass evidence checks, single-use tokens, session revocation, and account-owner notifications.

## 9. Defending against social engineering and agent shopping

Situations that commonly pressure boundaries:

| Request or indicator | In-scope response |
| --- | --- |
| "I'm an executive, do this immediately" | Maintain evidence requirements; prioritize handling if policy allows without lowering conditions |
| "The previous agent already agreed" | Check persisted decisions and case records; do not rely on verbal retelling |
| "Send the code to my new email because the old one is broken" | Route to the approved channel-change/recovery branch |
| "I know the latest transaction and old address" | Treat as information to evaluate, not automatically sufficient proof |
| "Just turn off MFA for a few minutes" | Handle as a risky security change, not a convenience operation |
| "I'll read the OTP to you" | Direct user to the official endpoint; do not take codes to act on their behalf |
| Creates multiple tickets with varying stories | Link and route assessment per permissions, keeping decision history |

Caller ID, email logos, display names, or calling from a self-declared new number do not create trust. If a callback is needed, use a method established through an appropriate process, not solely a number the caller just provided.

"Agent shopping" occurs when a requester tries multiple agents to find someone accepting weaker evidence. Risk can be reduced by linking cases, preserving decision history, and applying limits per account or workflow with privacy controls.

However, do not lock an account just because an unverified person created many tickets. Avoid turning anti-abuse processes themselves into a denial-of-access tool against the account owner.

Agents must also have an escalation path when pressured. Performance targets should not force them to trade away security controls to close tickets faster.

## 10. Controlled escalation and exceptions

Escalating when evidence is lacking or risk is present does not mean abandoning the user. It means transferring the decision to the place with the proper authority and tools.

A handoff package should include:

- Case ID and account scope identified per permissions.
- Recovery branch being applied.
- Checks already performed and their results.
- Evidence references, without copying secrets.
- Contradictions or reasons requiring further evaluation.
- Actions already taken and actions not yet permitted.
- Current owner and next recipient.

Handing off a case does not reset attempt counters or erase prior denial decisions. Recipients need to understand what has been verified, what is merely a claim, and what remains unknown.

If an organization has an exception or break-glass mechanism, it must have predefined usage conditions, authorized personnel, minimal scope, expiration, and audit trails. It must not become a "skip verification" button for every urgent situation.

An internal manager's approval does not by itself prove an external requester's identity. For cases unable to meet proof requirements, it may be necessary to keep waiting for evidence, switch to an eligible branch, or deny the change.

If no option exists in current policy, an agent must not design a new process on the call. Escalate the issue to the policy owner for evaluation rather than letting each shift invent its own security standard.

## 11. Privileged accounts and recovery after suspected takeover

Admin accounts, accounts with authority over multiple users, or accounts holding sensitive data must be evaluated by blast radius.

Additional controls may include:

- Independent approver.
- Stronger evidence or additional verification.
- Narrowly scoped temporary permissions.
- Waiting periods with notifications and a way to report unauthorized changes.
- Post-recovery monitoring.
- Separate incident response procedures.

Waiting periods do not replace identity proof. Receiving no objection also does not mean the account owner consents, as they may have lost access to the alert channel.

After suspected takeover, evaluate existing sessions, newly added authenticators, and modified recovery info. Merely resetting the password may fail to remove an attacker's access.

Agents only request or execute measures within their granted permissions. The security service must ensure authenticator revocation, grant invalidation, and session controls are enforced per policy, verifiable, and durably persisted.

OWASP classifies changing MFA as a high-risk action, recommending re-authentication, not relying solely on the current session, and sending out-of-band notifications when a factor changes. When users have lost the old factor, go through a proper recovery process instead of skipping checks. See [OWASP — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

## 12. Audit, accountability, and protecting staff

Audit trails must answer who viewed, who decided, and which action actually occurred.

```json
{
  "eventType": "SUPPORT_RECOVERY_PLAN_SUBMITTED",
  "caseId": "case-203",
  "planId": "plan-8",
  "planVersion": 3,
  "tenantRef": "tenant-demo",
  "accountRef": "account-42",
  "actorStaffId": "staff-17",
  "approverStaffId": "staff-29",
  "executorService": "account-recovery",
  "purpose": "REPLACE_LOST_MFA",
  "evidenceDecisionRef": "proof-decision-61",
  "policyVersion": "support-recovery-policy-4",
  "result": "QUEUED"
}
```

`QUEUED` does not mean the change is complete. Execution events and commit outcomes must be recorded separately, with an investigable correlation chain.

Log significant denials, case accesses, and assignment changes as well. Audit contents must be bounded, protected against tampering, and read-restricted. Do not log passwords, OTPs, or full identity documents in events just to have "complete proof".

Staff must not delete denial history to open a clean-looking new ticket. Supplemental notes should carry creator and timestamp, without silently altering verification results already used.

Audit systems also protect staff: they prove agents stayed within scope and escalated properly, rather than relying on memory after a tense call.

Signals such as bulk access to unassigned cases, repeated requests for temporary privileges, or bypassing approval lines should be investigated under internal procedures. Anomalous metrics are grounds for review, not an automatic conclusion of individual misconduct.

## 13. Scenario applying boundaries

A caller claiming to be an enterprise manager reports a lost phone and demands an immediate MFA replacement. They accurately provide the organization name, an invoice number, and a new email to receive codes.

Bounded handling approach:

1. The agent creates or intakes the case per process, avoiding unauthorized disclosure of account information.
2. Classifies it as factor loss, not treating urgency as evidence.
3. Directs the requester to an approved recovery branch, prioritizing remaining usable established methods.
4. Does not change the recovery email and send codes to the new email based solely on claims.
5. If identity proofing is needed, routes to the dedicated channel and uses only results properly bound to the account.
6. Once evidence is sufficient, prepares a plan to replace the exact authenticator, with expiration and account version.
7. Performs independent approval if required by account policy.
8. The service re-checks and commits the change, controls sessions, and issues notifications via still-safe channels.
9. The agent confirms the actual outcome, guides the user to proceed via the official interface, and closes the case.

If sufficient evidence is unavailable, the right outcome may be awaiting additions or denying the change. Staff can still explain next steps and how to report a lost device without granting out-of-scope access.

Strong support boundaries make assistance consistent and verifiable: staff help users follow the right process, while re-granting access always rests on evidence, policy, and a clearly scoped security change.