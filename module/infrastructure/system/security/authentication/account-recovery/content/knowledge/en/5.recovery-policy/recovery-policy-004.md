# High-Value Account Rules: Recovery Rules for High-Value Accounts

In the **Recovery Policy** chapter of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, a high-value account is one where takeover or loss of access can cause severe consequences. That value may stem from administrative privileges, sensitive data, transaction approval authority, ability to alter security policies, or the organization's overall dependence on the account.

Secure recovery must help the account owner return when losing a password, MFA, passkey, or authentication device, while preventing adversaries from turning fallback paths into a bypass around strong authentication. For high-impact accounts, the question is not just “are conditions met to change the password,” but also “which factors may be replaced, which session may be created, and which privileges may be restored.”

This lesson develops how to express those rules as enforceable policy, addressing identity verification, single-use tokens, anti-abuse, approvals, and session controls. The configurations and scenarios here are design examples, not a uniform requirement set applicable to every system.

## 1. Learning Objectives

After this lesson, you will be able to:

- Classify accounts by impact of takeover and impact of lockout.
- Define mandatory conditions that low risk scores or urgency claims may not bypass.
- Select recovery paths aligned with the lost factor type and remaining evidence.
- Separate credential-change privileges, session-creation privileges, and sensitive-action execution privileges.
- Design approvals, exceptions, revocation, and auditing for privileged accounts.
- Recognize limitations when multiple pieces of evidence depend on a single device, mailbox, or sync account.

## 2. Identifying High-Value Accounts by Real Impact

Do not equate high-value accounts solely with celebrities, high-paying customers, or executive titles. A rarely used account with permissions to modify SSO configuration can cause greater impact than an account marked VIP purely for revenue.

| Characteristic | Possible Consequence of Takeover | Policy Implication |
|---|---|---|
| Administering users or resetting MFA for others | Lateral takeover across many accounts | Protect both the ability to recover others and the admin account itself |
| Editing SSO configuration, auth policies, or system locks | Altering trust boundaries across multiple services | Identify the proper component with recovery authority; restrict local exceptions |
| Broad access to sensitive data | Large-scale exposure of data or business secrets | Control both post-recovery sessions and data export capabilities |
| Approving high-impact actions | Triggering hard-to-reverse changes | Do not automatically restore approval rights merely because credentials changed |
| Sole administrator or critical operations account | Organization may lose administrative access | Prepare backup factors and delegates before an incident occurs |
| Creating API keys or granting app permissions | Adversary establishes persistent access outside current sessions | Include these mechanisms in inspection and revocation scope |

### Tiering to Select Policy

A system may distinguish standard accounts, high-impact accounts, and critical privileged accounts. Tier names and counts are internal choices. What matters is tying each tier to concrete conditions: accepted evidence, approval authority, post-recovery restrictions, and handling when all factors are lost.

Both sides must be weighed: harm from mistakenly admitting an adversary and harm from rejecting a legitimate owner. A strict policy lacking fallback options for a sole administrator creates pressure to break process during an incident.

### Protecting Classification Itself

Protection levels must be determined from authoritative server-side data, such as effective permissions, tenant scope, and managed configuration. Never let clients submit `highValue = false` or allow support agents to unilaterally downgrade an account tier to make recovery easier.

If account permissions change while a case is open, the decision must be re-evaluated. Losing a current role does not prove prior risk disappeared: the account may have already created access keys, registered apps, or retained indirect privileges. Policy must specify when protection levels may be lowered and who holds authority to do so.

## 3. Separating Privileges Commonly Lumped Under “Recovery”

Valid evidence does not necessarily authorize every security change. At minimum, separate the following privileges:

| Privilege | Scope Requiring Decision |
|---|---|
| Password reset | Allowed to replace the password secret of the exact account |
| Replace authenticator | Allowed to enroll a new factor and handle the lost factor per case |
| Change recovery channel | Allowed to alter where future recovery privileges are delivered |
| Post-recovery session creation | Which authentication level and restrictions the session carries |
| Restore sensitive operations | When policy editing, permission granting, data export, or high-impact approvals are allowed |
| Issue new access credentials | Whether creating recovery codes, API keys, or device trust tokens is permitted |

For example, a token issued to reset a password must not automatically disable MFA. A case approved to replace an MFA device also does not automatically allow switching the recovery email to a new address.

For high-value accounts, limited access may be granted first, restoring sensitive operations only after defined additional conditions are met. This must be an API-enforced state; showing a warning in the UI alone is insufficient.

## 4. Mandatory Policy Conditions

The rules below provide a framework for internal policy. Exact thresholds must match the service's impact and real fallback paths.

| Rule Group | What Must Be Specified | Example Flaws to Prevent |
|---|---|---|
| Account and scope | Every piece of evidence, approval, and grant binds to exact subject, tenant, and operation | Using approval from one account for another account |
| Evidence | Specify accepted combinations and exclusion rules | Password alone suffices to delete MFA blocking an adversary |
| Trusted channel | Changing a channel is a separate security decision | Receiving code at newly entered email and using it to change MFA |
| Privileges | Do not downgrade protection level through the recovery flow itself | Temporarily dropping admin role to traverse a weaker path |
| Approvals | Approver has authority, meets auth requirements, and cannot self-approve | Case subject uses another session to self-approve |
| Approved content | Decision binds to change version and has an expiration | Changing target email after approval was granted |
| Continuation grant | Narrow, time-bound, and usage-limited grant | One token reused multiple times to enroll multiple authenticators |
| Execution | Check and consume grant atomically with the change | Two concurrent requests succeeding with the same grant |
| Post-recovery | Specify revocations and when sensitive rights reopen | Changing password while leaving adversary's session or passkey active |
| Exceptions | Predefined criteria, authority, and scope | Urgency claim turning into permission to skip every step |

### Risk Scores Do Not Replace Mandatory Conditions

Signals such as familiar device or familiar location can guide extra checks. They must not automatically waive mandatory requirements for privileged accounts. Conversely, an unfamiliar IP does not automatically prove fraud since someone who lost their device may be using another machine.

Decisions should be structured in two layers: first verify mandatory conditions; then use risk signals to require extra steps, route to review, or pause. A low risk score must never validate a prohibited evidence combination.

## 5. Matrix by What the User Lost

| Scenario | Possible Inputs | Rules for High-Value Accounts |
|---|---|---|
| Lost password, still holds policy-accepted authenticator | Authenticate with remaining factor and reset evidence | Grant only necessary reset scope; do not auto-remove MFA or change channels |
| Holds password, lost MFA | Password and pre-established fallback paths | Password alone is insufficient to remove the missing MFA layer |
| Lost passkey device, holds valid backup passkey | Authenticate with remaining authenticator per policy | May use normal credential management flow if eligible, without forcing onto a weaker recovery path |
| Lost device, yet synced passkey remains usable | Ability to use passkey in another accepted environment | Evaluate both lost device status and sync account dependency domain |
| Lost all authenticators, holds backup codes | Recovery code and account-tier additional conditions | Explicitly specify what codes authorize; codes do not automatically restore full privileges |
| No authenticators and no fallback channel access | Pre-designed verification and exception-approval workflow | Do not pivot to personal questions or a new email to solve missing evidence |
| Both device and mailbox suspected compromised | Evidence and channels independent of compromised components | Treat as potential takeover; do not rely solely on that mailbox |

Every rule needs a handling path when conditions are unmet: supplement evidence, route to appropriate workflow, deny change, or handle as incident. You cannot demand the user prove themselves with the exact authenticator they lost and call that a viable recovery option.

For passkeys, account recovery generally means granting authority to enroll a replacement authenticator or using remaining credentials. Service backends do not inherently possess the ability to retrieve private keys from a lost device. Creating a new passkey with valid cryptography also does not prove the registrant owns the account; enrollment authority must be established first.

## 6. Evaluating Evidence Quality and Independence

Counting screens or code entries does not reflect true reliability. Ask which secret, device, channel, or approver each piece of evidence relies upon, and whether those components could be compromised together.

- Passwords and recovery codes stored in the same secret vault can both be exfiltrated if that vault is compromised.
- Two passkeys synced via the same account may both depend on that sync account's recovery; do not assume they are two independent backup sources.
- Email and SMS received on the same phone may both be lost when the device is compromised or unavailable.
- Two approvers trusting the same unverified claim do not create two pieces of identity evidence.
- ID photos can support a properly designed verification flow, yet do not prove authority to hold an organization's admin role.

Policy must describe evidence type, verification source, verification time, purpose, and acceptance criteria. Do not call asking for the same password twice two independent factors. Nor infer a fixed factor count solely from the label passkey; evaluate the actual authentication method and verified properties.

When using real-world identity verification, separate two questions: who the requester is, and which account, tenant, or role they are authorized for. Verifying an individual does not automatically authorize granting every privilege they request.

## 7. Translating Policy into a Stateful Flow

A flow for high-value accounts may use the following states:

```mermaid
flowchart TD
    A[Open case] --> B[Classify and lock operation]
    B --> C[Verify evidence per policy]
    C --> D{Meets mandatory conditions?}
    D -->|Not met| E[Supplement evidence or close appropriately]
    D -->|Met| F[Independent review if required]
    F --> G[Policy waiting period if required]
    G --> H[Re-check before issuing narrow grant]
    H --> I[Controlled credential replacement]
    I --> J[Post-recovery restricted access]
    J --> K{Conditions met to reopen sensitive rights?}
    K -->|Yes| L[Restore permitted privileges]
    K -->|Not yet| M[Keep restrictions and provide resolution path]
```

Not every case needs every optional step. Policy must specify when approval is needed, when waiting applies, and who may transition states. Denial, expiration, cancellation, or re-evaluation states must be explicitly modeled instead of leaving cases hanging indefinitely.

### What Must Be Bound to the Case

A case should hold account and tenant identifiers, requested operation, determined protection level, evidence check results, approved change content, and policy version. These values originate from authoritative systems; clients cannot self-assert that an account is verified or belongs to a lower tier.

If an account receives additional privileges, evidence expires, a fallback channel is reported compromised, or policy changes, the case may require re-evaluation. Do not preserve an old decision indefinitely just because it was valid when the request opened.

### Waiting Periods Have a Limited Role

A waiting window aids detection and objection to a change. Policy must specify when it starts, cancellation conditions, how case modifications are handled, and post-wait execution conditions. No single fixed duration suits every account type.

An elapsed waiting period does not replace evidence, approvals, or latest-state checks. If alert channels are compromised or the user lost devices, lack of response also does not prove the request is legitimate.

## 8. Issuing and Using Scoped Recovery Grants

The example below illustrates a decision sequence, not complete production code:

```text
evaluate_recovery(case, account, server_evidence):
    require case.subject == account.id
    require case.tenant == account.tenant
    require case is active and not expired

    tier = policy.determine_protection_tier(
        opening_snapshot = case.protection_snapshot,
        current_authority = account.current_authority,
        relevant_security_history = account.security_history
    )

    rules = policy.resolve(tier, case.operation)
    require server_evidence belongs to this case and purpose
    require server_evidence satisfies rules.mandatory_evidence
    require approvals satisfy rules.authority_and_separation
    require case.approved_change_version == case.current_change_version
    require waiting_condition_satisfied_if_required(rules, case)
    require latest_security_state_allows_recovery(account, case)

    additional_decision = risk_policy.evaluate(account, case)
    if additional_decision requires more review or evidence:
        return PENDING_ADDITIONAL_CHECKS

    return issue_grant(
        subject = account.id,
        tenant = account.tenant,
        operation = case.operation,
        case_id = case.id,
        change_version = case.current_change_version,
        expiry = rules.grant_expiry,
        use_limit = 1
    )
```

At execution, the server must re-verify the grant, operation scope, change version, and relevant security state. Validating a token at the start of a request and then letting arbitrary payloads edit email, MFA, and roles is insufficient.

Grant-bearing tokens must be generated via cryptographic randomness or properly designed cryptographic mechanisms, be time-bound, and be protected in storage, transit, UI, and logs. For random tokens stored server-side, hashes may be stored instead of plaintext tokens; that measure does not protect tokens already leaked from email or browsers.

When using recovery codes, evidence consumption must be controlled at the stage where policy accepts it; do not let one code simultaneously authorize multiple verified cases. Case continuation grants must also be restricted to single use. Do not consume secrets simply because an email scanner prefetches a link via a page-read request.

Within an execution transaction or equivalent consistency guarantee, the system replaces only the authorized credential, marks the grant used, and records the outcome. Repeated submissions must be rejected or return the existing result per design, without creating unexpected credentials or sessions.

If policy, revocation state, or required evidence cannot be determined, never default to granting access. The system must provide clear status and support options while keeping legitimate access paths intact unless grounds exist to suspend them.

## 9. Approvals and Exceptions for Privileged Accounts

### Authority Does Not Come from Self-Declaration

Approvers must be determined from managed permissions within the organization and corresponding tenant. Claiming to be a manager, emailing with a familiar display name, or being nominated by the requester does not confer authority.

Approvers must authenticate at an appropriate level, inspect the exact change content, and confirm per workflow. Policy must block self-approval, including when one person holds multiple accounts that the management system can identify as the same principal.

For critical accounts, an organization may require multiple independent roles to approve. This is a risk-and-operations choice; simply adding more signers does not fix weak evidence. Define what each signer checks and which part they are authorized to decide.

### Support Agents Are Not Automatically Authorized to Make Every Change

Separate permissions for case intake, evidence verification, approval, and execution. APIs must enforce permissions by role and tenant. A support note reading “verified” must not function as cryptographic evidence or unlock administrative privileges.

For accounts managed by a central identity provider, relying services should not locally recover privileges via weaker paths. Policy must specify decision ownership across the organization, identity provider, and application.

### Preparing for a Sole Administrator

If only one administrator exists, requiring another administrator's approval will be impossible. Prepare an advance fallback such as a protected backup authenticator, registered custodian, provider workflow, or emergency account with dedicated lifecycle governance.

Do not wait for an incident and then let an unauthorized person confirm, or treat waiting longer as sufficient to waive approval. If the organization accepts the risk of zero fallback paths, explicitly document the possibility of unrecoverability upon total factor loss and design operations accordingly.

### Emergency Access Is Not a Blanket Exemption from Policy

Emergency accounts or procedures need an accountable owner, privilege scope, storage safeguards, usage monitoring, and termination conditions. Temporary privileges sufficient for a specific operational need may be issued if the model allows, rather than immediately restoring all rights of a disputed account.

Every exception needs justification, an approver, and an appropriate expiration. Afterward, clean up issued credentials and re-verify security posture. An “emergency” checkbox toggled by the requester must not waive mandatory conditions.

## 10. Post-Recovery Session and Sensitive Privilege Controls

### Explicitly Define What Must Be Revoked

Policy must address existing sessions, refresh tokens, unused recovery tokens, device trust markers, lost authenticators, and new factors potentially added by an adversary. Never assume changing a password automatically revokes everything.

With self-contained access tokens, resource services may continue accepting them until expiration if they only check signatures and expiry. Early revocation requires an enforced mechanism across components, such as online state checks or appropriate security-version checks. Incrementing a database column has no immediate effect if token consumers do not check that column.

Revoking sessions also does not automatically delete passkeys, API keys, or granted app permissions. When compromise is possible, inspect sensitive changes over the relevant window and handle each credential type via its own mechanism.

### Post-Recovery Sessions May Be Restricted

A restricted session might allow viewing case status, enrolling an approved factor, or completing remaining verification steps. It should not simultaneously allow editing auth policies, minting long-lived access keys, or approving high-impact actions unless policy allows.

Restrictions must be enforced across all relevant APIs and services, including legacy endpoints that bypass the UI. Do not merely attach a banner on the homepage while still letting the same session call admin APIs.

### Conditions to Reopen Privileges Must Be Verifiable

Reopening may require completing enrollment and verification of a new authenticator, obtaining additional approvals, resolving open alerts, and completing a defined restriction period. Exact requirements depend on account tier and protection goals.

Completing enrollment of a new authenticator only proves the new method works per the tested mechanism; it does not undo a mistake if the prior decision permitting enrollment admitted the wrong person. Hence, both privilege granting and privilege reopening require protection.

## 11. Practical Scenario: Replacing MFA for an Admin Account

Ha administers users and security settings for an enterprise system. The account is classified as critical privileged. Ha lost the phone containing the MFA app, still knows the password, and has backup recovery codes stored in a backup location. The recovery mailbox was also used on the lost phone and therefore cannot automatically be treated as independent of that device.

In this example, the organization pre-defined an MFA replacement path: a valid recovery code submitted via the official interface, one independent approver with tenant authority, a policy waiting period, and restricted post-change access. This combination is an illustrative organizational choice; it does not claim to suffice for every privileged account.

### How Policy Applies

1. Server identifies the protection tier from actual permissions and opens an `authenticator.replace` case. Correct password alone does not grant MFA removal.
2. Ha submits a recovery code through the official interface. Server verifies and consumes the code per policy, binding the result to the case; support staff do not receive the raw code.
3. The approver uses a separate account meeting required authentication strength, reviews case scope and evidence per workflow. The approver may not arbitrarily alter the recovery email as an ad-hoc addition.
4. The case undergoes the waiting period if applicable. A new alert or objection may trigger case re-evaluation; timeout does not automatically override alerts.
5. Before execution, the system re-checks evidence, approvals, account privileges, and change version. The grant allows replacing MFA only for the exact account in the case.
6. The new authenticator is enrolled and verified per workflow. Lost factors, sessions, and related continuation grants are handled per policy, coordinated with the change to prevent unintended authorization states.
7. Ha receives a defined restricted session. Privileges to edit SSO config, create long-lived access credentials, and recover other users' accounts reopen only once corresponding conditions are met.
8. Audit logs record execution outcome and actual revocation handling. Notifications go to appropriate channels; not solely to a new address provided by the requester.

If Ha has neither recovery codes nor any other backup evidence, the system must use the organization's pre-designed all-factors-lost path. It cannot substitute HR trivia questions or a new email just to close the ticket.

If an adversary obtains a recovery code and can influence an approver, risk remains. That is why code storage, approver accounts, review grounding, and post-change detection must all be protected.

## 12. Abuse Prevention and Availability Protection

High-value accounts are also targets for disruption. If an unverified recovery request can lock out the sole administrator or revoke all sessions, an adversary can strip the organization of operational access without bypassing authentication.

Separate limits for request origin, case state, and account state. Rate limits, attempt caps, and resend throttles must curb abuse while leaving a path for legitimate users. Relying solely on IP can impact an entire organization behind shared NAT and fails to stop distributed sources.

Public responses must not unnecessarily disclose that an address belongs to a critical admin tier or uses a specific fallback path. Information needed for review is visible only to authorized reviewers with logged access.

### Audit and Verification Data

Store case ID, account, tenant, operation, protection tier, policy version, evidence type, approver, timestamp, and outcome. Distinguish an approved decision from changes actually applied, especially when notifications or revocations in external services fail.

Do not log tokens, passwords, recovery codes, or MFA secrets. If identity documents exist, collect only necessary data, restrict viewers, set retention periods, and protect processing. Storing large volumes of documents does not make a policy stronger.

### Explainable User Experience

Users should know which operation they are recovering, which conditions remain unmet, whether a waiting period applies, and how to reach official support. Never promise a guaranteed completion time if review conditions are not yet satisfied.

Fallback paths must account for users without devices, without access to old email, or with accessibility constraints. Evidence-collection methods may vary within approved options while the operation's protection goal must still be met.

## 13. Policy Behavior Verification Table

| Scenario | Required Behavior |
|---|---|
| Client claims account is not high-value | Server still selects policy from authoritative data |
| Has password yet failed MFA | Not allowed to self-replace MFA or add passkey |
| Has eligible backup passkey | Allowed to use appropriate auth and credential management flow, not forced onto weaker evidence |
| Enters new email and receives code there | Only confirms control of new email; channel-change privilege evaluated separately |
| Requester is also the approver | Not counted as independent approval when policy requires separation |
| Account receives additional privileges while case is open | Re-evaluate under appropriate protection tier before execution |
| Target or operation changed after approval | Prior decision cannot be used for new content |
| Two requests use the same grant concurrently | Only one valid execution per usage limit |
| Waiting period ends yet evidence was invalidated | Do not automatically grant access solely because time elapsed |
| Restricted recovery session calls admin API directly | API enforces restrictions even when UI is bypassed |
| Password changed while suspicious API key remains | Continue handling API key per incident scope; do not treat password change as complete remediation |
| Stranger opens repeated requests for sole admin | Anti-abuse does not turn into indefinite account lockout |

This table describes outcomes to verify when implementing policy. Criteria must cover failure branches and concurrent states, not only the successful recovery path.

### Signs a Policy Has Flaws

- All account types use the same email OTP to replace all factors, even when normal sign-in has stronger requirements.
- Staff can downgrade an account tier, change channels, and self-approve the same case.
- Notifications are sent post-change only to the newly added channel.
- An exception has no expiration or no identifiable accountable person.
- Session is restricted in the UI yet can still create access keys via API.
- No prepared plan exists for a sole administrator losing all factors.

## 14. Applied Exercise

**Prompt:** A system lets admins recover using a password and an email code. If email is unavailable, support agents may change the email after asking for company name and customer ID. After setting a new password, the system grants a full admin session without checking recently added passkeys or API keys.

**Tasks:**

1. Identify the assets and privileges placing this account in the high-impact group.
2. Point out which step turns identifying info or a new channel into recovery authority.
3. Design separate conditions for password reset, MFA/passkey replacement, channel change, and reopening admin privileges.
4. Propose an operable all-factors-lost path without using public information as replacement evidence.
5. Describe how to enforce session restrictions and handle access mechanisms an adversary may have created.

**Analysis hint:** Passwords may be leaked; company name and customer ID are not inherently secret; a new email is controlled only by whoever supplies it. Classify via authoritative data, bind evidence and approvals to specific operations, re-check before execution, and handle post-recovery access rights according to actual architecture.

## 15. Key Takeaways

High-value accounts require recovery rules grounded in the consequences of takeover and lockout. Policy must specify which evidence is accepted, who holds approval authority, which changes are permitted, and when sensitive privileges reopen.

Do not allow a leaked factor, a requester-chosen channel, or operational pressure to dismantle other layers of defense. Fallback paths must be prepared in advance, usable upon real factor loss, and enforced via narrow grants, session controls, revocation, and auditing commensurate with the account's impact.