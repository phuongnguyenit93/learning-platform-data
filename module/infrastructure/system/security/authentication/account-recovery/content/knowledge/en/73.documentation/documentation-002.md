# Recovery policy documentation — Account recovery policy documentation

## 1. Policy documentation must enable decision-making

An account recovery system may be implemented across multiple endpoints, queues, notification providers, and support tools. Yet the core security decision remains: **when is a person permitted to change an authentication method or regain access to an account?**

If the answer exists only in developers' memories or scattered code branches, teams easily apply conflicting rules:

- Backend requires a recovery code while support staff only ask a few personal details.
- The UI states changing the password signs out all devices, while old access tokens remain valid.
- Onboarding docs describe a waiting period, yet an internal API can skip that delay.
- The lost-passkey flow falls back to email without assessing the altered assurance level.
- A new configuration has been deployed, yet complaint handlers are still reading the old policy.

**Recovery policy documentation** is the documentation that defines the scope, conditions, limits, and responsibilities of account recovery. It must be clear enough for designers, implementers, support agents, and reviewers to reach the same consistent decision when facing the same situation.

Within a secure account recovery module, documentation must cover lost passwords, MFA, passkeys, and devices, while addressing risk evaluation, identity verification, single-use tokens, anti-abuse, and session controls.

A good policy does not promise that every request will succeed in recovery. It explains cases that are permitted, require additional evidence, must wait, or cannot safely be granted access.

## 2. Distinguish policy from related documentation

Do not cram every detail onto one overly long page and treat it as the sole source for all audiences.

| Document type | Primary question | Example content |
|---|---|---|
| Policy | What is permitted, and under what conditions? | Minimum evidence before replacing MFA |
| Standard or control profile | Which parameters and controls must be satisfied? | Token TTL, attempt budget, secret storage requirements |
| Procedure | Who executes which steps? | Steps for processing a manual recovery case |
| Runbook | How to handle specific operational incidents? | Code delivery provider outage or suspected token exposure |
| Protocol/API contract | How do components exchange data and state? | Idempotency, errors, callbacks, attempt versioning |
| User guidance | What must users prepare and do? | Storing recovery codes, reporting uninitiated requests |
| Threat model | Which attack paths are being controlled? | Compromising email and then resetting MFA |
| Decision record | Why was a rule chosen or changed? | Rationale for adding a waiting period |

Policy can reference other documents, but should not use "see implementation" to evade critical decisions. If granted authority depends on a waiting period or evidence type, readers must be able to find a versioned rule with an accountable owner.

Conversely, policy does not need to copy every database column name or every SDK retry line. Those details can change without altering authorization conditions.

### 2.1. Normative rules and explanatory content

Documentation should clearly distinguish:

- **MUST:** condition that must be enforced within the stated scope.
- **MUST NOT:** prohibited action.
- **SHOULD:** reasoned default choice; deviations require justification and authority.
- **MAY:** permitted option when relevant conditions are satisfied.

These can be organizational drafting conventions. If keywords follow a specific standard, cite the standard and how it is applied rather than mixing meanings.

Unclear example:

> The system should check carefully before resetting MFA.

Implementable and auditable example:

> Before granting authority to replace MFA, the system MUST confirm an approved evidence set for the account class and factor-loss scenario. An existing session, if it does not meet the policy's re-authentication conditions, MUST NOT be used alone as the sole evidence.

The second rule still needs links to the evidence table and re-authentication requirements, yet clearly specifies the action, conditions, and prohibition.

### 2.2. Examples do not automatically become active policy

This lesson uses illustrative rule IDs, tables, and schemas. They are documentation design templates, not an approved policy or live configuration of any specific system.

A draft missing decision values, approvers, or control rationales must be marked as a draft. Never push placeholders into production and default to the most permissive value.

## 3. Identify document identity, ownership, and validity

A policy needs a stable identity to answer "which rule governed this recovery attempt?"

Governance fields typically include:

| Field | Purpose |
|---|---|
| Policy ID | Stable policy identifier |
| Revision | Immutable published content version |
| Status | Draft, approved, active, superseded, or retired |
| Owner | Role accountable for content |
| Approver | Role with authority to approve |
| Approved at | Approval timestamp |
| Effective from | Planned effective timestamp |
| Applies to | Products, tenants, account classes, and covered flows |
| Control profile | Versioned set of related parameters/controls |
| Review trigger | Event or cadence requiring review |
| Replaces | Previous version being replaced |
| Related decisions | Risk analysis records and related changes |

Distinguish **approved**, **past effective date**, and **fully deployed**. A document bearing an effective date does not prove every node, mobile app, or support tool is enforcing the right revision.

There should be a deployment record linking the policy revision to application versions, configurations, and rollout scope. If rolled out by cohort, it must be clear which cohort is actually governed by which rule.

Do not store secrets, API keys, or user data in these governance fields. Approver identities and edit histories must also be managed under appropriate access controls.

## 4. Specify scope and recovery scenarios

### 4.1. Distinguish tasks by remaining authentication capability

"Lost password" does not adequately describe an account's security state. A user might still hold a valid passkey or might have lost all authentication methods.

An initial scope matrix:

| Situation | Question to clarify | Decision type to document |
|---|---|---|
| Forgot password, holds eligible authenticator | Can the user re-authenticate at the required level? | Credential replacement/binding within an eligible session |
| Lost MFA, still has password | Is the remaining password sufficient to replace MFA? | Supplementary evidence set and scoped grant |
| Lost one device holding a passkey | Is another passkey or authenticator still available? | Distinguish single-device loss from loss of all authentication means |
| Lost all factors | Is a pre-established recovery method configured? | Recovery codes, contacts, or other eligible workflows |
| Lost email/phone channel | What independent channel or valid method remains? | Do not verify via the channel suspected lost |
| Suspected account compromise | Which factors and sessions might an attacker control? | Containment, verification, and removal of unauthorized changes |
| Organizational or privileged account | Who holds decision authority and who owns the account? | Tenant policy, role permissions, and extra controls |

[NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery) distinguishes recovery when required authenticators are lost from changing a password when still able to authenticate via another authenticator. Internal documentation should preserve this distinction to avoid misapplying a weaker recovery path.

### 4.2. Do not infer assurance solely from method names

Two codes sent over email do not automatically constitute two independent factors. Email and phone numbers both recoverable through one compromised account may share a common point of failure.

Similarly, labeling an account "has MFA" or "has passkey" does not fully describe its assurance. It is necessary to understand how authenticators were enrolled, their usage conditions, and replacement impacts.

If an organization claims compliance with an AAL or IAL level, the policy must cite the standard version, scope, and applicable requirements. Do not self-assign AAL2 simply because the UI shows two verification steps.

### 4.3. Identify out-of-scope entities

Policy must also state boundaries, such as:

- Recovering the application account is not synonymous with recovering the user's email account.
- Revoking authentication rights at the relying party does not imply deleting keys on every device or passkey sync vault.
- Accounts managed by an identity provider may require handling at the IdP, while the system must still manage its own local sessions and permissions.
- Restoring access does not automatically lift restrictions imposed for other reasons.

Boundaries help support teams give accurate explanations and prevent tests from relying on non-existent guarantees.

## 5. Document the evidence and risk model

### 5.1. Every evidence type requires usage conditions

Do not merely list "email, SMS, recovery code, manual support." For each type, describe:

1. What it proves and what it does not prove.
2. How it is established or bound to the account.
3. When it may have been exposed or lost trustworthiness.
4. Whether it must be combined with another method.
5. Which actions it authorizes.
6. When it must be invalidated or rejected.
7. At what level evidence and outcomes are audited.

For example, controlling a newly supplied address only proves the ability to receive messages at that address under test conditions. It does not by itself prove the actor is the owner of the existing account.

For recovery under suspected compromise, do not rely solely on a recently added or modified contact factor. Prior trustworthy basis is required per policy and required assurance level.

### 5.2. Option tables must also record disallowed cases

An internal table template:

| Option | Conditions to evaluate | Limits to document | Permitted outcome |
|---|---|---|---|
| Active authenticator | Meets re-authentication requirements for the action | Do not treat old sessions as replacing all checks | Grant scoped authority to replace authenticator |
| Saved recovery code | Pre-issued, still valid, safely verified | Combination rules depend on account class | Continue approved recovery flow |
| Issued recovery code | Pre-established channel accepted for the scenario | Email compromise, SIM swap, delayed delivery risks | Complete proof step per rules |
| Recovery contact | Pre-registered with an appropriate process | Not any acquaintance calling to confirm | Execute exact contact procedure |
| Identity re-verification | Established linkage to account and approved flow | Not all accounts have initial proofing records | Decide per applicable profile |
| Manual support | Approved role, tooling, and permitted evidence types | Must not create a control bypass path | Scoped, audited decision |

This table alone does not fully define which combinations suffice for a given assurance level. Actual policy must specify permitted combinations per scope rather than leaving staff to mix and match.

NIST SP 800-63B-4 describes recovery method classes and varying requirements by IAL/AAL context; application-specific options must be grounded in documented risk analysis. When claiming compliance, cross-reference [section 4.2](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery) in full rather than picking one convenient option from a table.

### 5.3. Risk signals are not absolute proof of ownership

IP addresses, familiar devices, locations, transaction history, and contact-change timestamps can support risk scoring. They can also be spoofed, shared, or legitimately altered.

Policy should specify which signals can:

- Increase verification requirements.
- Apply a waiting period.
- Route to manual review.
- Reject an option.
- Assist investigation prioritization.

Never turn a familiar IP or answers derived from public information into standalone authority to reset MFA.

Do not write vague rules like "if it looks trustworthy, skip." Exceptions require criteria, authority, limits, and decision records.

## 6. Write testable authorization rules

Each key rule should have a stable ID. A structured template:

~~~text
Rule ID:
Scope:
Trigger:
Required evidence:
Decision:
Permitted actions:
Prohibited actions:
Validity and invalidation:
Failure handling:
Audit evidence:
Owner:
Related controls and scenarios:
~~~

The following example shows an illustrative rule:

~~~text
Rule ID: RCV-AUTHZ-01
Scope: Product flows issuing recovery grants.
Trigger: Evidence set meets requirements at evaluation step.
Required evidence:
  Verifier result and policy decision from trusted sources,
  bound to the exact attempt and target account.
Decision:
  Issue grant strictly for the approved action.
Permitted actions:
  Execute only the identified credential/authenticator replacement.
Prohibited actions:
  Use grant as a full-access session.
  Use grant to change another channel or factor outside scope.
Validity and invalidation:
  Per applicable control profile and active revocation rules.
Failure handling:
  Deny grant when evidence is missing, expired, or mismatched.
Audit evidence:
  Rule revision, decision, scope, and references excluding secrets.
~~~

This is a rule-format example. To publish, references like `control profile` must resolve to specific approved documents and parameters.

### 6.1. Rules should also describe denial branches

A rule saying "allow reset if token is valid" typically omits:

- Which tenant does the token belong to?
- For what purpose is the token valid?
- Is the token bound to the right attempt and subject?
- Has the token already been used or superseded?
- Has the account's security version changed since issuance?
- Does an active policy or incident hold block execution?
- How are two concurrent requests arbitrated?
- If commit succeeds but response delivery fails, how do retries work?

Each question may be answered in the corresponding policy, profile, or protocol, but requires a clear traceability path.

### 6.2. Do not leave security requirements solely on the client

Waiting periods, attempt limits, scope restrictions, and completion authority must be enforced at an authoritative server-side component.

Documentation may guide the client to show countdown timers or disabled buttons, but never treat those as security controls. Legacy clients or direct API callers must remain subject to the exact same conditions.

## 7. Document tokens, codes, and abuse limits

Policy sets principles; the control profile holds concrete values by method type and applicable scope.

### 7.1. Secret and recovery grant lifecycle

Items to document:

- Secret generation method matching the mechanism and security requirements.
- Protection of verifier data and associated keys.
- Bindings to tenant, account, attempt, purpose, and generation.
- Validity start, expiration, and clock rules.
- Single-use consumption conditions and atomic execution.
- When old codes become invalid upon re-issuance or replacement.
- Behavior on invalid use, duplicate use, expiration, or revocation.
- Scope for cancelling unused codes/grants after recovery or incidents.
- Data access permissions and places where secrets must not be logged.

Do not apply one uniform lifetime across saved recovery codes, channel-delivered codes, and recovery grants. These serve different purposes under different conditions; lifetimes must be decided per profile and applicable requirements.

[OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) outlines principles for cryptographically random codes/tokens, storage protection, single-use, and appropriate expiration in reset flows. When translating these into policy, specify where each control is enforced.

### 7.2. Distinguish types of limits

| Limit | Policy question to answer |
|---|---|
| Verify budget | How many evidence verification attempts are allowed per challenge or attempt? |
| Resend budget | How many resends and within what window? |
| Attempt creation budget | How many attempts can be created for the same scope? |
| Cooldown | After an action, how long must one wait before trying again? |
| Recovery hold | Before a sensitive action, what waiting period or review is required? |
| Manual review target | What is the target handling SLA for the support team? |

These concepts are not interchangeable. Exhausting a verify budget does not necessarily require locking all sign-in capability for the account. A manual review target is also not a promise to auto-grant access once enough time passes.

### 7.3. Avoid creating denial-of-service vectors against account owners

If a public request can lock sign-in for any named account, recovery becomes a harassment tool.

Documentation must clarify how rate limits affect attempts, channels, accounts, tenants, and request origins, while also documenting how affected legitimate users are handled without disclosing whether an account exists.

Resending must not silently wipe out the entire failed-attempt budget. When replacing codes or switching attempts, aggregate limits must still be accounted for under anti-abuse design.

## 8. Document the state machine and decision points

An illustrative diagram for documentation:

~~~mermaid
flowchart TD
    A[Request recorded] --> B[Select permitted method]
    B --> C[Collect and verify evidence]
    C --> D{Conditions met?}
    D -->|Not yet| E[Wait for more or terminate]
    D -->|Prohibited| F[Reject with audit record]
    D -->|Met| G{Hold or approval needed?}
    G -->|Yes| H[Wait and re-check conditions]
    G -->|No| I[Issue scoped grant]
    H --> I
    I --> J[Execute permitted mutation]
    J --> K[Complete post-recovery controls]
    K --> L[Conclude successfully]
~~~

Diagrams aid comprehension but cannot replace transition tables. For each transition, describe the actor, preconditions, side effects, retry limits, and invalidation conditions.

### 8.1. Points requiring explicit definition

- Does "request received" mean an attempt was persisted or merely that an HTTP request arrived?
- Does "code sent" mean provider accepted, delivered, or user proved receipt?
- What authority does "evidence passed" grant, and for how long?
- Is "manually approved" a policy input or can it directly mutate credentials?
- Does "completed" include mandatory session controls?
- Does "expired" apply to a challenge, a grant, or the entire attempt?
- Which attempts/grants are affected by "cancelled"?

Without clear definitions, teams can all use the word `"verified"` while assuming completely different privileges.

### 8.2. Satisfied evidence may become unusable by the final step

Between verification and commit, the account might change factors, a code may be revoked, or an incident hold may be enabled. Policy must state which conditions must be re-checked right before executing the operation.

Never assume a past decision remains valid indefinitely. Grants should carry scope and security bindings to prevent applying evidence from an old account state to a new state.

Conflict behavior must also be documented: cancel, require re-verification, hold, or reject. Never blindly proceed simply because the UI already displayed "verification successful."

### 8.3. Partial failures and idempotency

If the credential changed but the finalization step failed, the system must know what state it is in, which privileges are already effective, and which step may be retried.

Policy defines safety requirements and completion criteria. Protocols/runbooks describe how to restore consistency. Never send a full success notification while a mandatory security condition remains unmet.

## 9. Specify post-recovery privileges and sessions

Documentation saying only "reset successful" usually misses the most critical question: afterward, who still has access to the account and what can they do?

### 9.1. Recovery grants differ from application sessions

Policy must distinguish at least:

- State of participating in recovery.
- Scoped authority to execute one recovery operation.
- Normally authenticated session.
- Privilege to perform sensitive actions post-recovery.

A grant allowing a new password should not implicitly allow reading data, changing email, adding passkeys, and executing transactions. If any such actions are permitted, explicit rules per scope are required.

For password resets, OWASP guidance recommends having the user sign in via the normal authentication mechanism after setting the password, rather than automatically creating a full authenticated session. Policy must define this behavior consistently across web, mobile, and API. See [Forgot Password: User Resets Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password).

### 9.2. Document invalidation scope

A table is needed per recovery type:

| Object | Decision to document |
|---|---|
| Existing sessions | Keep, re-authenticate, restrict, or revoke under which scenarios? |
| Refresh tokens | Which tokens/families are revoked and when? |
| Access tokens | Which mechanism invalidates access and what is the maximum latency? |
| Trusted devices or remember-me | Are they still usable after the change? |
| Suspected compromised authenticators | How are they suspended or invalidated? |
| Unused recovery tokens/grants | Which objects are cancelled to prevent reverse recovery? |
| Backup recovery codes | When are they consumed, re-issued, or rotated by method? |
| API keys and other app grants | Are they in incident scope or handled by a separate workflow? |

Never write "immediately signs out all devices" if the architecture only revokes refresh tokens while self-contained access tokens remain accepted until expiry. Either change the mechanism to meet the requirement, or accurately document the limitation and accepted risk.

For accounts suspected of compromise, policy must address both sessions and recovery-factor changes made by an attacker. Changing the password alone may not restore control. See [OWASP: Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

### 9.3. Post-recovery restrictions need clear release conditions

Some products restrict changing contact channels or performing sensitive actions for a period after recovery. If applied, documentation must state:

1. Which actions are restricted.
2. Start and end times.
3. Additional verification or review conditions.
4. Who has authority to resolve appeals.
5. What happens if the user initiates another recovery.
6. Notification and accessibility support.

Waiting periods do not manufacture identity proof. Waiting long enough does not compensate for an unsubstantiated verification workflow.

## 10. Specify channel and authenticator changes

Changing an email, phone number, or adding an authenticator is a common takeover path if allowed prematurely during weak recovery.

### 10.1. Distinguish verifying a new channel from authority to replace the old channel

Someone can create a new email address and receive a code there. That does not prove they are authorized to change the target account's recovery email.

Policy must record:

- Conditions authorizing channel replacement.
- How control of the new channel is proven.
- Whether notification via previously established channels is required.
- When the new channel becomes eligible for recovery use.
- Conditions for cancelling or handling unauthorized changes.
- Which tokens/grants are invalidated when channel bindings change.

Never automatically restore an old contact channel simply because it once existed; that channel may have been abandoned or compromised. Processes must evaluate current security state and relevant binding history.

### 10.2. Losing a passkey device has no single answer

Documentation must distinguish device-bound passkeys from passkeys synced via a provider mechanism, as well as other authenticators still usable.

Do not instruct support to "delete all passkeys and let them sign in with email" as a default procedure. Scope must be properly verified, determining which authenticators are no longer trusted and what conditions govern binding new authenticators.

The system can invalidate credentials stored at the relying party without being able to delete key copies on a user's device. Documentation must clearly state what the system does and its limits.

### 10.3. Do not rely solely on an open session to replace MFA

A session may have been stolen or created at an insufficient authentication level. Factor-replacement policy must define re-authentication requirements, risk evaluation, and appropriate notifications.

[OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa) emphasizes that MFA reset methods must be selected based on context and must not become an MFA bypass. Documentation must therefore not convert a support friction point into an unchecked reset privilege.

## 11. Notifications, explanations, and user rights

### 11.1. Define which events require notification

A notification matrix may include:

| Event | Notification purpose |
|---|---|
| Recovery initiated per policy conditions | Help detect unwanted requests |
| Recovery codes issued or rotated | Provide awareness of recovery capability changes |
| Hold or review step triggered | Explain status and next steps |
| Credential/authenticator replaced | Detect unauthorized changes |
| Contact channel changed | Provide awareness of control-transfer risk |
| Recovery completed | Confirm outcome and provide account protection guidance |
| Request suspended due to incident | Explain how to obtain safe support |

Do not default to sending every detail to every address ever seen on the profile. Rules are needed for choosing established addresses, channel security state, and requirements by account class.

If applying NIST SP 800-63B-4, fully cross-reference the corresponding notification requirements in [Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b.html#account-notifications). The illustrative table here does not replace those requirements.

### 11.2. Public responses and internal content may differ in detail

Public endpoints must limit leaking account existence, MFA configuration, or linked phone numbers. Documentation should distinguish:

- Messages returned to unverified callers.
- Statuses permitted for display after conditions are met.
- Reason codes for systems or authorized staff.
- Audit content for investigation.

Generic messages must not turn into inaccurate internal reports. The system must still record the true decision for operations and dispute resolution.

Errors, latencies, and redirect flows must also be examined, not just wording. An endpoint returning identical text but exhibiting different behavior per account can still leak information.

### 11.3. Provide a path to report uninitiated requests

User documentation must show how to report unauthorized recovery, how to contact support, and what information should not be shared.

A "this wasn't me" link must not automatically become a bearer credential capable of altering all account privileges. The effect of this button must be explicitly designed: logging a report, opening an investigation workflow, or triggering a pre-evaluated protective action.

Notifications should not contain unnecessary passwords or recovery secrets. Support guidelines must consistently forbid asking users to read OTPs, recovery codes, or passwords to staff over normal chat/phone calls; evidence submission must go through an approved mechanism.

## 12. Policy for manual support and exceptions

### 12.1. Manual support is a controlled workflow

A manual process requires:

- Roles permitted to intake cases and roles permitted to review/approve.
- Conditions for identifying the right account and tenant.
- Permitted types of evidence to collect or inspect.
- Data that must never be used as sole evidence.
- Tools, privileges, and action boundaries.
- Conditions requiring a second approver or escalation to specialists.
- Decision lifetime and scope of issued grants.
- Audit logging, notifications, and appeals handling.

Permission to open a ticket does not equal permission to approve. Permission to approve does not necessarily equal permission to execute every change.

Having two staff members agree provides separation of duties, yet does not magically turn weak evidence into strong evidence. Policy must still define the decision basis.

### 12.2. Prevent social engineering via conversation

Attackers may know a victim's name, purchase history, or public information, then apply pressure claiming "urgent need."

Documentation must provide responses and handling paths for:

- Requests to skip waiting periods.
- Requests to switch to a contact address just provided by the caller.
- Requests to send codes to someone claiming to be an administrator.
- Profiles with conflicting information.
- Cases where the requester has a work relationship with the support agent.
- Multiple contacts across different agents looking for someone lenient.

Support agents need a way to escalate cases and explain decisions without inventing evidence or revealing sensitive controls.

### 12.3. Exceptions need records and strict limits

An exception record typically captures:

~~~text
Exception reference:
Requested action:
Reason normal path cannot be used:
Affected scope:
Evidence evaluated:
Risk and compensating controls:
Approver and authority:
Allowed actions:
Validity and expiration:
Revocation conditions:
Audit and notification requirements:
Follow-up owner:
~~~

An exception does not mean deleting decision history or granting a shared admin account to the requester. If minimum safety standards cannot be met, the outcome may be denial or offering support that does not alter privileges.

Emergency access mechanisms for operations staff must be defined separately. Do not use system administration "break-glass" access as a default method for recovering user accounts.

### 12.4. Insufficient evidence means no access granted

If a user loses all established methods and the account lacks an eligible verification process, support should not promise "we will definitely get it back."

Policy should explain permitted options: supply additional evidence per procedure, escalate to an authorized tier, wait for alternative conditions, or conclude unrecoverable. Support for data export, billing, or creating a new account, if offered, requires its own policy and does not automatically transfer ownership of the old account.

## 13. Handling unavailable dependencies

A policy must work even when verification components, providers, or state stores fail.

| Situation | Requirement to clarify |
|---|---|
| Notification provider fails | Wait, retry, or switch to an approved method; never treat accepted as delivered |
| Verifier unreachable | Do not grant authority based on unverified checks |
| Policy engine missing config | Never silently fall back to weaker conditions |
| Grant store disconnected | Do not issue grants where single-use or revocation state cannot be checked |
| Session revocation data delayed | Apply safe state and do not falsely report completion |
| Mandatory audit/record fails to write | Stopping, waiting, or restricting behavior must be pre-decided by risk level |
| Suspected key or secret compromise | Execute containment workflow and invalidate affected scope |
| Notification channel suspected compromised | Choose another channel and process permitted by policy |

Distinguish "no evidence of rejection" from "an affirmative grant decision." A timeout is not an approval.

If offline or queued operations are supported, policy must specify which conditions are evaluated at intake and which must be re-checked at execution time. A decision valid yesterday may have been revoked before today's job runs.

Runbooks should contain operational procedures, yet policy must clearly decide whether access can be granted in degraded states.

## 14. Multi-tenant and privileged accounts

### 14.1. Establish a shared control baseline and additive scope

In multi-tenant systems, documentation must define:

- Minimum baseline controls applied universally.
- Which parameters tenants are permitted to configure.
- Which tenant changes require separate approval.
- Rules for handling conflicting or missing configuration.
- Who has authority to change policy and effective dates.
- Revision traceability per tenant.

Never let one tenant arbitrarily lower controls on an account shared across the entire platform. Clarify whether accounts are global identities, tenant-local identities, or linked memberships.

A tenant administrator may have authority to manage memberships without having authority to recover a user's global identity. This distinction must appear clearly in both support docs and API authorization.

### 14.2. Scope bindings must be checked at every step

Attempts, evidence, grants, and final actions must all bind to the exact tenant and subject per the identity model. Do not rely solely on client-supplied headers to determine full scope.

Policy should require rejecting evidence or grants belonging to the wrong tenant, account, or purpose. Protocols must describe binding mechanisms and how under-contextualized callbacks are handled.

### 14.3. Privileged accounts require dedicated rules with owners

Workflows for administrators, users with financial authority, or operational accounts may require additional controls. Documentation must specify how these groups are identified and what happens if privileges change during recovery.

Do not check group membership only at the start and ignore later changes. If an account is elevated mid-flow, rules must prevent completing with an older, weaker set of conditions.

Service or machine accounts may need separate credential rotation procedures; do not assume an email-based user flow applies to every identity type.

## 15. Versioning and in-flight attempts

### 15.1. Four versions that may differ

| Version | Represents |
|---|---|
| Document revision | Approved policy content |
| Policy/config revision | Condition set and parameters being enforced |
| Evidence/schema version | Representation of evidence or decisions |
| Application release | Application code build enforcing controls |

A new build does not imply a policy change. Conversely, a feature flag or configuration can alter security behavior without changing the build.

Audit logs should correlate meaningful versions at each decision point. There is no need to embed full policy text in every log, yet references must exist to look up the corresponding immutable version.

### 15.2. Do not merely record "attempt uses policy from creation time"

Pinning revisions helps reproduce decisions, yet rules for current conditions are still needed:

- Authenticator was just reported compromised.
- Recovery address was invalidated.
- Tenant was suspended.
- Incident hold or kill switch was enabled.
- Grant or generation was revoked.
- Old policy was found to contain a flaw.

Policy must state which conditions always apply at the final step, even for attempts started under an older revision.

A design may keep the original revision to explain the flow while forcing current deny/revocation checks before sensitive actions. This is a choice that must be documented, not an automatic consequence of storing a version string.

### 15.3. Transition rules for normal changes

When bumping a revision, decide how in-flight attempts are handled:

1. Permitted to continue until a defined deadline.
2. Required to supplement or re-verify.
3. Migrated using a designed state transition process.
4. Cancelled and restarted.

Do not apply relaxations from a new policy to old evidence without compatibility review. Nor extend old tokens' lifetimes simply because a new profile sets a longer duration.

User notifications and support plans must be prepared if a change affects many in-flight attempts.

### 15.4. Rollbacks must separate deployment from security authority

Code rollbacks must never accidentally restore consumed tokens, revoked authenticators, or evidence marked untrusted.

Change documentation must specify schema compatibility, conditions the old version cannot safely enforce, and rollback limits. If the previous release does not understand a newly mandated control, reverting to it may not be a valid option.

## 16. Policy framework template for organizing content

A practical structure may look like:

~~~text
1. Purpose and security objectives
2. Scope and out-of-scope entities
3. Terminology and normative conventions
4. Roles, authorities, and responsibilities
5. Account classes, factor-loss scenarios, and assurance requirements
6. Permitted evidence and condition combinations
7. Recovery grant issuance rules and scope limits
8. Tokens, retries, resends, cooldowns, and waiting periods
9. Attempt lifecycle and partial failure handling
10. Credential, authenticator, and recovery channel changes
11. Post-recovery sessions, privileges, and restrictions
12. Notifications, support, appeals, and accessibility
13. Exceptions, dependency failures, and incident handling
14. Audit, personal data, and retention
15. Multi-tenant and privileged groups
16. Versioning, rollout, transitions, and rollback
17. Traceability, acceptance criteria, and review
18. Profile appendices, decision records, and related documents
~~~

Organizations do not have to use the exact same numbering. What matters is locating every required decision without having to guess across contradictory passages.

An illustrative metadata block:

~~~yaml
policyId: RCV-POLICY-EXAMPLE
revision: draft-1
status: DRAFT
ownerRole: Identity Security Owner
approvalRole: Security Policy Authority
scope:
  product: Example Application
  flows:
    - password-replacement
    - mfa-recovery
    - passkey-recovery
    - compromised-account-recovery
controlProfileRef: RCV-CONTROL-PROFILE-DRAFT
decisionRecords:
  - RCV-DECISION-EXAMPLE-01
~~~

This YAML snippet is an example inside documentation, not a deployable config file. Role names and references must resolve to the actual organization before moving `status` to an active state.

### 16.1. A complete rule must link to active parameters

If the control profile specifies lifetimes or budgets, include concrete values, units, measurement start points, reset scopes, and change conditions. Do not leave strings like `"short"`, `"reasonable"`, or `"too many tries"` as the entire requirement.

Different parameters must stay separate. For example, challenge validity, grant validity, attempt deadline, and approval decision retention should not share one field merely because all are measured in time.

### 16.2. What to write in decision appendices

A decision record may state:

- Problem or attack path being addressed.
- Options considered.
- Chosen option and rationale.
- Impacts on users, support, and accessibility.
- Residual risks.
- Data or events that trigger revisiting the decision.

This helps maintainers understand why a rule exists. They will be less likely to remove it simply upon seeing complexity in code.

## 17. Trace from rules to enforcement and test scenarios

Policy documentation can read nicely yet remain unenforced. Link each critical rule to its control point and how outcomes are observed.

An illustrative table:

| Rule ID | Decision | Required enforcement point | Verification scenario | Secret-free observable data |
|---|---|---|---|---|
| RCV-SCOPE-01 | Grant usable only for right purpose/tenant/subject | Verifier and completion endpoint | Use grant on wrong tenant or switch action | Decision and scope mismatch |
| RCV-ONCE-01 | Grant allows only one valid consumption | Atomic transition at state source | Two concurrent requests | One valid commit, remaining safely handled |
| RCV-EVID-01 | Evidence set must meet flow requirements | Policy decision and final-step check | Missing or untrusted evidence | Rule revision and decision |
| RCV-HOLD-01 | Mandatory holds cannot be bypassed by client | Server transition | Modify client or call API directly | Hold active, action denied |
| RCV-SESSION-01 | Policy session conditions are completed | Session/authz control plane | Old session continues accessing | Enforcement state and defined latency |
| RCV-SUPPORT-01 | Support holds only permitted scope | Internal tooling and authorization | Staff lacking approval role | Actor role, decision, and reference |
| RCV-REVOKE-01 | Current revocations are respected | Authorization/execution step | Grant revoked after verification | Denial per current state |

These names are traceability examples, not test reports for an existing system.

### 17.1. Test scenarios go beyond the happy path

Expected outcomes should be documented for:

- Token expiring right at the boundary.
- Two concurrent consumptions.
- Resend after multiple failed attempts.
- Changing contact channel while recovery is pending.
- Delayed, duplicate, or unverifiable provider callbacks.
- Support actor holding authority in a different tenant.
- Policy revision changing between verification and commit.
- Session protection incomplete despite credential change.
- Mandatory audit logging unavailable.
- Missing policy configuration.
- User holding only a legacy client.
- User relying on assistive technology unable to perform a specific UI step.

A rule lacking expected behavior on failure branches will typically be decided ad hoc at the worst possible moment.

### 17.2. Observe enforcement, not just request emission

If policy requires revoking session access, a `"revocation requested"` log is insufficient. If policy requires a waiting period, a `"countdown displayed"` event is insufficient.

Documentation must specify which operational evidence reflects actual behavior, alongside that evidence's limits. This prevents mistaking `"has logs"` for `"control satisfied."`

## 18. Audit, data, and retention

### 18.1. What must be explainable after a decision

Records should suffice to answer:

- Which scope did the attempt belong to and which recovery type did it process?
- Which rules/revisions were used?
- Which evidence types were checked and what were the results?
- Which actor or component made the decision?
- What scope did the grant have, and when was it issued/consumed/revoked?
- Which credentials, authenticators, or sessions were affected at the reference level?
- Were there exceptions, holds, or partial failures?
- Were notifications requested and to what delivery milestone did they reach?

Audit logs must not contain the actual secrets used to recover the account. Nor should identity document scans be stored in general application logs just for inspection convenience.

### 18.2. Distinguish verifier outcomes from raw evidence data

Many decisions only require references and verifier results; raw sensitive data, if genuinely needed, must have appropriate storage and access controls.

Policy must specify processing purposes, who may view, retention duration, and incident-related data handling. Do not arbitrarily choose `"forever"` retention out of fear of lacking future data.

Specific durations and obligations depend on applicable context. Documentation should point to organizationally defined retention and data governance policies rather than inventing one universal number for all jurisdictions or data types.

### 18.3. Retain history without retaining every secret

Correlation references, state versions, policy revisions, outcomes, and timestamps can be retained. Investigating whether a token was used does not require storing the raw token.

If a secret leaks into logs, treat it as a data incident under the corresponding process. Do not distribute log excerpts further through public docs or tickets.

## 19. Publication, training, and documentation maintenance

### 19.1. Layer content by audience

User content needs clarity: preparation steps, supported options, published wait times, post-recovery rights, and how to report abuse.

Support content needs decision clarity: permitted evidence, authorized operations, escalation paths, and how to explain denials.

Technical content needs enforcement clarity: state transitions, versions, scope, invalidation, and observability.

Certain abuse-detection details may be access-restricted, yet flow security must never depend entirely on hiding a rule. Authorization controls must remain effective even when attackers know how the system works.

### 19.2. A policy change requires updating derived artifacts

Places prone to drift include:

- Help pages and translations.
- Email/SMS/push copy.
- Support scripts and training.
- API contracts and reason mappings.
- Control profiles, feature flags, and configs.
- Test scenarios.
- Dashboards and metric definitions.
- Incident runbooks and traceability records.

If translations are not yet updated, a clear and safe handling path for affected users is needed. Updating only the main English page is insufficient.

### 19.3. Review upon risk changes and operational evidence

Review triggers may include:

- Adding authenticators or recovery options.
- Changing providers or identity models.
- Account takeover or secret exposure incidents.
- Detecting false positives or failures in specific user cohorts.
- Changes in session revocation capabilities.
- Changes in reference standards or applicable requirements.
- Discovering support tooling capable of bypassing policy.
- Discrepancies between documentation and deployed behavior.

A high recovery success rate does not by itself prove a policy is sound. It must be read alongside abuse data, unauthorized recoveries, false blocks, latencies, and telemetry gaps. An experience improvement is only meaningful while preserving safe authorization conditions.

## 20. Examples turning vague sentences into usable rules

### Example 1: "If they have email, allow MFA reset"

Problem: fails to define when the email was established, whether compromise is suspected, whether it suffices for the account class, and what authority the reset includes.

Better phrasing:

> Accept the email option only within recovery combinations approved for the corresponding account class and scenario. A channel added by the requester within the same flow MUST NOT be used alone as the sole basis for MFA replacement authority. Every grant must be scoped strictly to the reviewed operation.

### Example 2: "Token is valid for a short time"

Problem: lacks units, start anchor, token type, and invalidation events.

Better phrasing:

> Token lifetime is sourced from the versioned control profile for the matching method. The profile document specifies the start anchor, expiration conditions, re-issuance rules, attempt budgets, and revocation events. The server enforces these conditions upon token use.

The actual profile still needs concrete values; the policy sentence does not replace that part.

### Example 3: "Support can handle special cases"

Problem: one sentence can open an entire security bypass.

Better phrasing:

> Staff may only exercise permissions and evidence types listed in the corresponding support procedure. Out-of-scope cases must be escalated to an authorized role; escalation does not by itself grant recovery authority. Exceptions require a reference, scope, expiration, and audit.

### Example 4: "Once the password is changed, the account is secure"

Problem: attacker sessions, unauthorized authenticators, or unused recovery links may remain.

Better phrasing:

> Completion conditions depend on the recovery scenario. For suspected compromise, the process must handle affected authentication objects and sessions within the defined scope, and review unauthorized recovery changes before declaring control restored.

### Example 5: "Use the latest policy"

Problem: decisions become non-reproducible, in-flight attempt handling is undefined, and new rules are conflated with emergency revocations.

Better phrasing:

> Each decision point records the enforced revision. Transition policy defines how existing attempts are handled. Active denials and revocations are checked under published rules before executing sensitive actions.

Policy documentation succeeds when readers can identify **authorization conditions, action scope, failure handling, and decision evidence sources**. It must bridge implementation and operations while remaining clear enough that users never rely on promises exceeding the system's actual protective capabilities.
