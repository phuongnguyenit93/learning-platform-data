# Support identity verification — Identity verification in support-assisted account recovery

## 1. Why is the support department a security boundary?

When losing a password, MFA, passkey, or authentication device, users may no longer be able to go through the normal sign-in flow. Support helps them access an alternative process, but also becomes a target for attackers trying to take over an account by persuading a highly privileged agent.

In SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY, support-assisted verification must answer a specific question: **does the requester have sufficient evidence to be permitted to perform the recovery action on this exact account?**

Opening a ticket, reading personal details accurately, or speaking persuasively does not by itself answer that question. Staff need a process with clear policies, verification tools, and permission boundaries, rather than making gut-feel decisions.

Support can coordinate verification steps, view necessary results, and forward the case to an approver. Changing credentials must still be checked and executed by the backend using clearly scoped recovery authority.

OWASP classifies changing MFA factors as a high-risk action, recommending re-verification with an already registered factor when available and not relying solely on the current session. When users lose a factor, an appropriately designed recovery flow is required rather than dropping verification requirements just because an agent is involved. [Source: OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

## 2. Four distinct questions in a support case

| Question | What must be determined | What must not be inferred |
| --- | --- | --- |
| Which account is this about? | Account and tenant from authoritative data | Anyone who knows the identifier is the account owner |
| Is the evidence trustworthy? | Source, validity, and evidence check results | The submitter of the evidence is the subject of that evidence |
| Is the requester bound to the evidence? | Control or association verified by an accepted method | All actions on the account are permitted |
| Is the recovery action permitted? | Purpose, risk, policy, and approved scope | Any credential or contact detail may be changed |

NIST SP 800-63A-4 distinguishes identity resolution, evidence validation, and verifying the participant's binding to the checked identity. This separation prevents treating an ID photo as the entire verification process. This article uses those concepts to design support recovery without claiming the illustrative process meets a specific IAL or AAL. [Source: NIST SP 800-63A-4 — Identity Proofing](https://pages.nist.gov/800-63-4/sp800-63a.html).

For example, someone holding a photo of an ID bearing the name Nguyen An has not yet proven they are Nguyen An. Even if their real-world identity is verified, it must still be determined whether the account requesting recovery was previously bound reliably to that identity.

For an account registered under an alias that has never undergone real-world identity verification, a newly presented ID document does not by itself prove account ownership. Do not treat a self-declared display name or matching name as the missing bridge.

NIST SP 800-63B-4 states that recovery via repeated identity proofing requires matching against a previously established identity; accounts that have not been identity-proofed do not have a reproofing option under this mechanism. Therefore, the recovery plan must align with existing evidence and relationships rather than adding an "ID shortcut" at the support desk. [Source: NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

## 3. Attack patterns to include in the design

Attackers may already know the victim's name, email, phone number, transaction history, or HR details. They may also control a hijacked session, mailbox, or phone number.

| Scenario | Risk | Required control |
| --- | --- | --- |
| Claims to be an executive needing urgent handling | Agent skips mandatory steps | Process does not change by claimed rank; escalation follows policy |
| Knows extensive personal information | Leaked data is treated as an authentication secret | Do not use static knowledge as decisive proof |
| Requests changing email then sending codes to the new email | Attacker creates their own proof channel | Separate verification from contact channel changes |
| Spoofs caller ID or display name | Communication channel is mistaken for verified identity | Callback or challenge via an existing trusted channel |
| Provides a screenshot of a logged-in session | Compromised session or edited image | Verify via protocol and backend results |
| Sends stolen documents or fake video | Visuals look convincing but lack sufficient trust | Proofing method checks source and participant appropriately |
| Opens multiple tickets with different agents | Finds someone easier to convince | Link cases and preserve decision history |
| Alters ticket target after approval | Approval is reused for another action | Bind decisions to an immutable snapshot and scope |
| Internal staff abuses privileges | Self-verifies and changes credentials | Least privilege, separation of duties, and audit |
| Reuses an old approval decision | One piece of evidence grants recovery repeatedly | Expiration, single-use, and current-state checks |

There is no need to conclude the requester is an attacker before applying these limits. Limits are normal conditions for sensitive actions, applied consistently across all corresponding cases.

## 4. Selecting evidence by policy and account relationship

### Prioritize pre-established methods

An account may already have a backup factor, recovery code, or recovery contact registered. Support should direct users to the official verifier for permitted methods instead of asking them to read secrets over a call.

Methods that may be considered depending on policy:

| Method | Value it can provide | Limits that must be evaluated |
| --- | --- | --- |
| Remaining usable registered factor | Proves control of a factor bound to the account | Must fit the purpose; an active session does not replace a factor |
| Previously issued recovery code | Recovery authority granted beforehand by the system | Single-use, still valid, and checked via verifier |
| Challenge to a pre-verified channel | Proves control of that channel | Channel may be compromised; not sufficient alone for all actions |
| Pre-established recovery contact | Assistance based on a registered recovery relationship | Must verify the exact contact and policy scope |
| Re-verifying identity bound to the account | Matches against an existing identity relationship | Requires appropriate method and source, not just looking at a photo |
| Authoritative organization source | Cross-checks established personnel or admin authority | Do not trust a new introduction email or self-proclaimed manager |

There is no universal rule that "any two pieces of evidence" are always sufficient. Two screenshots taken from the same compromised email do not constitute two independent sources. An email and phone number changed simultaneously by an attacker also do not necessarily add meaningful trust.

Calling a number on file may be useful under a policy, but it does not eliminate call-forwarding or SIM-swap risks. A familiar email address is also not safe by default when the suspected incident involves that very mailbox.

### Information with a supporting role only

Date of birth, address, relatives' names, device names, last few digits of payment info, invoice numbers, or old email contents can help locate a record or spot contradictions. Answering those questions correctly should not be treated as the sole evidence to replace MFA or transfer account ownership.

NIST SP 800-63A-4 does not permit knowledge-based verification/authentication as an identity verification method within that guidance's scope. This is also a basis for avoiding help desk designs built around static personal knowledge questions. [Source: NIST SP 800-63A-4 — Identity Verification](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-verification).

Do not expose stored data and ask the caller to confirm "true or false". That approach can both leak victim data and help the caller pass subsequent steps.

### Never require users to disclose secrets to staff

Staff do not need to know the current password, login OTP code, MFA seed, private key, session cookie, or full recovery code.

If a recovery code is an accepted method, the user enters it into the official verifier interface; staff only see the result and confirmed scope. Likewise, factor check results should come from the backend, not from user-submitted screenshots.

Do not ask users to install remote desktop tools or share an entire screen containing secrets just to prove ownership. Evidence collection channels must have clear scope and guidance.

## 5. Classifying the request before collecting evidence

Each case needs a specific purpose. "Cannot sign in" is an incident description, not an authorization scope.

| Request type | What needs clarification | Actions not automatically included |
| --- | --- | --- |
| Lost password | Which factors or recovery methods remain? | Disabling MFA or changing email |
| Lost MFA | Lost one factor or all authentication options? | Setting a password on the user's behalf |
| Lost passkey | Which other credentials or recovery paths remain? | Recovering a private key from the server |
| Lost device | Which authenticators and sessions are affected? | Revoking all related accounts or tenants |
| Suspected account takeover | Which channels remain trustworthy and what evidence may be exposed? | Trusting the current session or mailbox by default |
| Organization request | Does the requester hold established administrative authority? | Transferring personal ownership based on a referral |

If the actual request is to register a new factor after authenticating with a remaining factor, apply the appropriate binding/replacement flow. Do not lower controls just because the ticket is labeled "support".

NIST distinguishes account recovery from forgetting a password while still able to authenticate with another authenticator. In practice, support must classify accurately to choose the right workflow rather than using a single "reset everything" permission for every situation. [Source: NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

Collect only the evidence types required for the selected process. A service that does not require real-world identity verification should not demand IDs and biometrics by default for every password reset.

## 6. Support workflow with clear decision points

An illustrative workflow:

~~~mermaid
flowchart TD
    A[Intake and define purpose] --> B[Evaluate permitted recovery methods]
    B --> C[Collect via protected channel]
    C --> D[Check evidence and account binding]
    D --> E{Meets policy requirements?}
    E -->|Insufficient yet| F[Supplement or route appropriately]
    E -->|Not met| G[Deny or close case]
    E -->|Met| H[Scoped approval]
    H --> I[Wait and notify if policy requires]
    I --> J[Backend re-checks before execution]
    J --> K[Single-use recovery and session handling]
~~~

### Intake

Create a `case_id`, record the requested purpose and intake source. Limit initial self-declared data, and do not treat claims as verified facts.

Public responses should not allow outsiders to infer whether an account exists or which methods are registered. For password resets, OWASP recommends consistent responses for existing and non-existing accounts; support systems must also avoid leaking differences via ticket receipts or automated replies. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

### Risk assessment

Consider account type, administrative privileges, recent contact channel changes, security events, and evidence contradictions. These signals determine additional checks or routing; they do not replace evidence.

Do not let self-declarations like "I am abroad" or "my phone was lost" disable risk detection controls. At the same time, a new location does not by itself prove fraud; legitimate users also change devices and locations.

### Collection and evaluation

The user provides evidence through the selected channel. The system records `evidence_ref`, source, check result, and bundle version. Staff only view the parts necessary for their task.

A result of "evidence uploaded" differs from "evidence validated", and both differ from "account binding confirmed".

### Approval and execution

Decisions must explicitly state the permitted action, additional conditions, expiration time, and reviewed data. The backend re-checks conditions at the time of use because account state may change after staff approval.

If evidence is lacking, switch to another policy-permitted method or handling path. Do not invent an easier extra question just to satisfy a step count in the UI.

## 7. Permission separation among intake, reviewers, and the system

One staff member may assist across multiple steps, but technical permissions should not allow them to skip missing steps on their own.

| Role | May be permitted | Not permitted by default |
| --- | --- | --- |
| Intake agent | Create case, explain flow, request proper evidence type | Disable MFA, change email, issue session |
| Dedicated reviewer | View necessary evidence, record results per method | Edit account facts directly to make evidence match |
| Approver | Approve recovery scope within authority | Approve all future changes on the account |
| Recovery service | Verify decision and execute permitted operation | Trust an "approved" status on the ticket system alone |
| Security team | Handle compromise indicators or defined exceptions | Use unscoped or unaudited exceptions |

For high-risk actions, an approver independent from the reviewer may be required. This is an additional policy control, not a rule that having two staff members makes weak evidence strong enough.

Staff permissions must be bound to tenant, account type, and action type. Permission to view a ticket does not automatically grant permission to view full identity records or execute recovery for an administrator of another tenant.

Support tools should display structured states: confirmed sources, missing steps, deadlines, and scope. Do not provide a generic "bypass" button to edit the account record directly, run SQL, or set credentials on the user's behalf.

If an emergency mechanism exists, it must be a separate exception process with corresponding authority, rationale, approval, scope, and audit trail. The label "emergency" does not turn a claim into evidence.

## 8. Turning verification results into a scoped decision

A status on a ticket only coordinates workflow tasks. Recovery execution authority must be stored and checked in an authoritative system.

Example of an internal decision record:

~~~json
{
  "decision_id": "decision-ref-82",
  "case_id": "case-ref-17",
  "case_version": 6,
  "tenant_ref": "tenant-ref-3",
  "account_ref": "account-ref-41",
  "purpose": "MFA_REPLACEMENT",
  "allowed_action": "START_MFA_REENROLLMENT",
  "policy_version": "support-mfa-v4",
  "evidence_bundle_ref": "evidence-bundle-ref-9",
  "evidence_bundle_version": 4,
  "account_security_epoch": 12,
  "recovery_contact_version": 7,
  "reviewer_ref": "staff-ref-21",
  "approver_ref": "staff-ref-35",
  "approved_at": "2026-11-24T05:00:00Z",
  "not_before": "2026-11-24T05:15:00Z",
  "expires_at": "2026-11-24T05:30:00Z",
  "state": "APPROVED"
}
~~~

IDs and timestamps are illustrative only. Wait windows and expiration periods must be determined by actual policy; do not copy these numbers as a universal safety baseline.

The record above is not a bearer token to send to the user. `decision_id` is only a reference, insufficient on its own for execution. If there is a user-facing grant or link, it must be a separate authorization mechanism that is protected, purpose-bound, and single-use.

`allowed_action = START_MFA_REENROLLMENT` does not mean disabling all MFA, changing email, setting a new password, or creating a full session. Other actions require separate scope and conditions.

### Binding the decision to the reviewed data

`case_version` and `evidence_bundle_version` identify the snapshot that was evaluated. An approved bundle should be immutable or have change-detection mechanisms. If the target account, purpose, or evidence changes, do not keep the old approval and proceed.

`account_security_epoch` and `recovery_contact_version` allow detecting certain security changes since approval. They must come from authoritative data, not be typed in by staff or updated to match at execution time.

When an account just changed a factor, altered a contact channel, or saw a new security event, re-evaluate according to policy. Do not "refresh" an approval record by merely changing the timestamp or epoch.

### Do not use channel changes for self-proof

A dangerous sequence is:

~~~text
Caller claims all factors are lost.
Agent changes email as requested.
System sends a code to the new email.
Caller enters the code correctly.
Agent concludes account ownership is proven.
~~~

The code only proves the caller controls the email they just chose. It proves no prior relationship with the account.

If a valid process eventually allows adding a new channel, that must occur after meeting independent conditions and within an approved scope. Do not use the new channel itself as the sole evidence to approve that change.

## 9. Backend re-verification before granting recovery

An illustrative execution flow:

~~~text
receive request to use decision
verify principal and service-call authorization
load authoritative account, decision, and workflow
lock or control concurrent updates in a consistent order

check:
    decision is unused, unrevoked, and unexpired
    not_before has passed if a waiting period exists
    tenant, account, purpose, and action match exactly
    evidence snapshot is still the approved snapshot
    policy allows using this decision in the current state
    security epoch and versions remain valid
    no hold or new security decision blocks execution

commit:
    mark decision as used
    create or transition workflow to the exact permitted step
    write corresponding audit/outbox events
~~~

This example grants authority to enter the MFA re-enrollment step. If the system chooses to use a decision to directly execute another change, that change must be clearly defined and its single-use property committed together with the protected operation.

Do not mark a decision as used in one transaction and then perform a non-idempotent change in another service without a recovery plan. For external components, use an `operation_id`, intermediate states, and reconciliation; a timeout does not always mean the operation did not occur.

Retrying the same operation should return or resume the result according to contract. It must not create additional recovery authority. If a decision expires before the user completes the step, do not renew it implicitly; re-evaluate or reissue according to policy.

At the step where the user actually exercises the grant, the backend still checks the single-use token, expiration, purpose, attempt limits, and account status. An approved ticket does not replace those checks.

Do not recover a passkey private key or old MFA seed via a support decision. The process may permit enrolling a new credential and revoking the lost credential within a defined scope.

## 10. Notifications, waiting periods, and session controls

### Notifications as detection and response capability

Notifications sent via existing trusted channels alert the account owner to important requests or changes. Contents should state the action type, time, and official response path, without containing passwords, OTPs, or full evidence.

Do not treat a successfully sent email as proof the user read it. Do not treat the lack of objection during a waiting period as an identity verification result.

If a channel is suspected of compromise, apply notification and verification alternatives based on risk assessment. Do not use silence on that channel to clear risk signals.

A waiting period can help detect or prevent certain rushed changes, but cannot fix insufficient evidence. A case that lacks eligibility remains ineligible after waiting.

### Do not create account lockouts from unverified claims

Outsiders may try submitting multiple "lost device" cases to deny access to the victim. Opening a ticket should not disable all credentials or lock the entire account by default.

Attempt limits, duplicate prevention, load limits, and correlation of related cases should apply to support channels. Defensive actions affecting an account must rely on policy and appropriate facts, not solely on an unverified claim.

Do not use a case denial decision as a reason to automatically reset the password or revoke sessions of the targeted user.

### After recovery is actually executed

There must be a policy covering old credentials, other recovery grants, and existing sessions. Scope depends on the recovery type and compromise scenario; do not assume registering a new factor automatically revokes old sessions.

Design choices may include a security epoch, revocation list, or session-service task. If revocation is pending at an external service, keep that state explicit and enforce policy-defined wait bounds; do not report "all sessions invalidated" merely because a command was sent.

The user continues through the designed post-recovery sign-in mechanism. Staff do not need to obtain a login session on the user's behalf or send new credentials via the ticket.

## 11. Managing evidence and decision trails

Support cases can contain more sensitive information than ordinary sign-in logs. Separate orchestration metadata from evidence content.

| Group | Appropriate data | Limit |
| --- | --- | --- |
| Orchestration ticket | Case ID, purpose, status, next step | Must not contain secrets or full copies of ID documents |
| Evidence store | Content required by the selected method | Narrow read permissions, protected channel, and retention period |
| Verification result | Evidence ref, method, result, timestamp, version | Do not equate "collected" with "verified" |
| Decision | Reviewer, approver, scope, policy, snapshot | Protect against silent post-approval modification |
| Audit | Intake, evaluation, decision, and execution events | Must not contain raw tokens, OTPs, or full identity records |

An audit trail may include:

~~~text
support.case.opened
support.evidence.recorded
support.evidence.evaluated
support.recovery.reviewed
support.recovery.approved
support.recovery.denied
support.recovery.authorization.consumed
recovery.authenticator.enrolled
recovery.authenticator.revoked
recovery.session_revocation.completed
~~~

These names are design examples. An approval event must not be emitted as meaning credentials have changed; an execution event is emitted only when the corresponding action has been confirmed.

Record evidence access, snapshot changes, and agent transfers. Do not allow an agent to silently delete a denial decision and reopen a ticket as if no issue occurred.

Case linking should use internal IDs and trusted tenant scopes. Do not log document numbers, emails, or full transcripts into metric labels. Do not automatically copy evidence content into audit exports or third-party analytics tools.

The process must specify which data must be kept, for how long, and who can access it. Collect only data serving the selected verification method; do not accumulate extra documents because they "might be useful later".

## 12. Two contrasting scenarios

### Legitimate user who still has a recovery code

Someone loses their MFA phone, but still has a recovery code issued during account setup.

The agent guides them to the official verifier. The backend verifies that the code belongs to the right account, is still valid, is unused, and enforces attempt limits. The agent does not ask them to read the code over the call or paste it into the ticket.

If policy allows this code to unlock the MFA re-enrollment step, the system grants that exact permission. The user enrolls a new factor through the protected flow; revoking the lost factor and handling sessions follow policy.

Support's outcome is helping the user traverse an existing recovery path while preserving single-use enforcement and backend checks.

### Caller who knows extensive info but only has a new channel

Someone claiming to be a key administrator accurately reads the company name, email, and invoice number, and asks to change to a new email to receive a recovery link.

That information may help locate the record, but does not yet prove authority to make changes. Staff do not change the email and use the new email as evidence, and do not skip steps due to urgency.

The case is routed to a defined recovery method or appropriate review path. Without eligible evidence, recovery authority is not granted. The response explains achievable steps and follow-up support paths without disclosing further account information.

If the caller is genuinely the account owner who lost all valid methods, that hardship must still be handled through a pre-designed process. It does not turn weak data into strong evidence.

## 13. When evidence is insufficient or standard methods are unusable

A system needs clear outcomes beyond `APPROVED`:

- **NEEDS_MORE_EVIDENCE**: specific evidence is missing that policy allows supplementing.
- **REFERRED**: forwarded to an authorized path or another suitable method.
- **DENIED**: facts do not meet requirements or unresolved contradictions exist.
- **EXPIRED**: the case or decision has exceeded its time limit.
- **CANCELLED**: the request was cancelled through an authorized mechanism.

These are illustrative states; each state needs a reason and an appropriate next step. Do not use `UNKNOWN` as a form of temporary approval.

Accessibility alternatives are needed for users unable to complete a specific method, such as another supported process or channel. Alternative paths must still satisfy policy requirements; staff must not lower requirements simply because the standard UI is difficult to use.

If an appeal or re-review is needed, the new case must maintain a link to the prior decision and point out new facts or errors to review. Do not let a requester cycle through agents and be evaluated as a brand-new case.

Support-assisted verification succeeds when the user has a path back into their account based on appropriate evidence, staff hold only necessary permissions, and the backend grants the exact permitted action. Persuasiveness in conversation does not replace account binding, and an approval decision must not expand into unlimited authority to make changes.