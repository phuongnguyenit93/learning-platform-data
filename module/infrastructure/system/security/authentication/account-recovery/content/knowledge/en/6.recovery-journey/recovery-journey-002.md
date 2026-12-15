# Decision Trees for the Account Recovery Journey

In the **Recovery Journey** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, a **recovery journey decision tree** is a decision tree that helps the system select a recovery path based on the access-loss scenario, usable remaining evidence, and the policy governing the requested action.

Users may forget their password, lose a phone containing TOTP, lose access to a passkey, or suspect device compromise. These situations should not all lead to a single "drop MFA and set a new password" button. Each path must have clear entry conditions, verification steps, permission scopes, and terminal outcomes.

A good decision tree helps the account owner find a viable path while preventing an adversary from choosing the least-checked branch to establish new access.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish user-declared information from server-verified evidence.
- Design decision trees for lost passwords, MFA, passkeys, or devices.
- Separate signing in with a remaining method from recovery branches when no sign-in capability remains.
- Identify transition points to suspected-compromise handling, manual review, or insufficient-evidence termination.
- Bind each branch to specific permissions instead of granting an all-powerful session in every case.
- Translate the decision tree into transaction states that can safely resume, expire, cancel, and complete.

## 2. What Problem Does the Decision Tree Solve?

Consider three users:

- An forgot her password but can still use her email and TOTP.
- Binh lost his phone containing TOTP but still has a passkey on another security key.
- Chi lost all authenticators and suspects her email has been compromised.

If all three are only routed to a "get an email code to turn off MFA" form, the system both inconveniences Binh and may create a takeover path against Chi's account. If all three are required to provide TOTP, An and Binh can still find a way forward, whereas Chi is driven into a dead end.

The decision tree needs to distinguish two questions:

1. **Which problem does the user want to fix?** This information helps with routing.
2. **What rights has the requester proven?** This is the basis for granting permissions.

The answer "I lost my phone" only helps with the first question. It does not by itself prove the requester is the account owner, and it does not authorize removing the second factor.

### Decision Trees and State Machines Have Different Roles

| Component | Primary question | Example |
| --- | --- | --- |
| Decision tree | Which path should be taken next? | If a usable authenticator remains, try verifying via that path |
| State machine | Where is the transaction now, and where may it transition? | Code sent but not verified means credentials cannot be reset |
| Recovery policy | Which evidence suffices for which action? | An email code may only allow password change, not removing MFA |
| Journey UI | What does the user see and do? | Guide them to use another method or return once evidence is ready |

A neat tree in the UI does not replace server-side policy and state. A branch is safe only when the API also rejects any shortcut bypassing that branch's conditions.

## 3. Inputs Needed Before Branching

There is no need to collect everything upfront. Gather only the data needed for the current step and clearly separate requester-submitted data from verified data.

| Input | Source | Role | Limitation |
| --- | --- | --- | --- |
| Problem encountered | User selection | Choose explanatory path and method to try first | Not proof of ownership |
| Account identifier | User input or authenticated session | Internally link the transaction to an account if one exists | Must not be used to publicly confirm account existence |
| Authenticator being tried | User selection and server enrollment data | Determine the appropriate verification step | Accepted only after the verification protocol succeeds |
| Prior recovery channel | Verified account profile | Choose where to send evidence if policy allows | A newly entered channel does not automatically become trusted |
| Suspected-compromise context | Declarations and legitimately collected system signals | Adjust recovery path and handling scope | Declaration alone is not enough to lock or alter someone else's account |
| Account type, requested action | Server and transaction data | Apply appropriate policy | Do not trust a client-supplied value claiming a low-privilege account |
| Verified evidence | Server-side check result | Allow transitioning to a higher-privilege step | Must still be valid, matching account, transaction, and scope |

For example, if a user chooses "I still have a backup code," the UI is allowed to open the code entry step. Only once the server verifies the code is valid, unused, and eligible for the action does the transaction move forward.

## 4. General Decision Tree

The diagram below depicts an illustrative design. Each product needs to select allowed paths according to policy and the methods it actually supports.

~~~mermaid
flowchart TD
    A[Start from official recovery point] --> B[Identify problem and create transaction context]
    B --> C{Compromise report or signal?}
    C -- Yes --> D[Assess incident and avoid sole reliance on suspected channel]
    C -- None recorded --> E{Policy-accepted sign-in path remains?}
    D --> E
    E -- Yes --> F[Actually verify using remaining method]
    F --> G{Sufficient authority for needed change?}
    G -- Yes --> H[Grant scoped permission for exact change]
    G -- Insufficient --> I{Suitable recovery evidence remains?}
    E -- No --> I
    F -- Verification failed --> I
    I -- Yes --> J[Verify evidence within recovery transaction]
    J --> K{Meets recovery path conditions?}
    K -- Yes --> H
    K -- Insufficient --> L{Supported review process exists?}
    I -- No --> L
    L -- Yes --> M[Await controlled review]
    M --> N{Request approved for specific scope?}
    N -- Yes --> H
    N -->|No| O[Terminate or supplement evidence per policy]
    L -- No --> O
    H --> P[Apply change and handle related credentials, sessions]
    P --> Q[Notify result and next access guidance]
~~~

The diagram has no edge saying "user says nothing remains so skip checks." Having insufficient qualifying evidence can lead to review, providing additional evidence, or terminating without recovery.

Nor does the edge "sign-in path remains" mean a single correct password entry suffices. That path must meet the authentication requirements currently applied to the account. If mandatory MFA is missing, knowing the password does not complete that sign-in path.

## 5. Common Access-Loss Branches

### 5.1. Forgot Password While Retaining Another Factor

If the service supports password resets, the user can proceed through a policy-accepted recovery channel. The outcome should be described with accurate scope: **password reset granted**.

If the account still requires TOTP after resetting the password, the journey must state this clearly. Users should not be led to believe the reset step also resolved losing TOTP.

An illustrative path:

1. The user selects forgot password.
2. The system processes the request with a public response that does not disclose account existence.
3. For an eligible account, the system sends a link or code to a verified channel per policy.
4. The server verifies the evidence and allows setting a new password.
5. The user proceeds to sign in under remaining applicable authentication requirements.

If the user reports having also lost the second factor, transition to the path appropriate for both issues. Do not automatically drop MFA just because the password was changed successfully.

### 5.2. Lost MFA While Retaining Another Sign-In Method

A user may lose TOTP on their phone but keep another method permitted by policy for sign-in. The journey should prioritize letting them try the remaining method before pushing them into an all-factors-lost workflow.

After authentication, the action of replacing MFA must still satisfy sensitive-change policy. An old sign-in session is not necessarily enough; the system may need re-verification and incident-context checks.

The granted permission might be "replace lost TOTP," rather than "allowed to change email, add passkey, and remove all factors." Session revocation or disabling of the lost factor must be clearly defined per policy.

### 5.3. Unable to Use Passkey on the Current Device

Being unable to use a passkey on the current device does not prove the user lost every passkey. The journey can let the user try:

- Another enrolled and still usable authenticator.
- A security key or other device supported by the service for authentication.
- A passkey available via ecosystem syncing, if the user still has access and the service supports it.

The service should only accept protocol-compliant authentication results. Saying "I recovered my sync account" is not by itself evidence to the application; the user must still authenticate using a credential accepted by the application.

Do not instruct users to email passkey private keys or treat an uploaded user file as a default substitute for passkey authentication.

For passwordless accounts, the journey should not automatically switch to "set a new password" if the product has no such path. Recovery may aim to allow enrolling a new authenticator once conditions are met, rather than creating an off-design authentication method.

### 5.4. Lost Authenticator Device

A single device can hold multiple items: passkeys, TOTP, signed-in email, backup codes, and app sessions. Therefore, the label "lost device" must be broken down into which rights and evidence are actually affected.

Users should be helped to determine:

- Is there any method on another environment that still works?
- Is the channel receiving notifications or evidence located on the lost device itself?
- Are backup codes stored separately, or only on that device?
- Do active sessions on the lost device need to be handled?

Users should not be asked to receive a code on a device they just declared they no longer control without offering another option.

A new device is a contextual signal to evaluate. It does not automatically prove fraud because legitimate account owners often have to use another device to recover.

### 5.5. Retaining Backup Codes or a Recovery Channel

Backup codes, email, or phone numbers can be policy-supported paths. The journey should clearly state usage conditions in understandable terms, while the server must verify real validity and scope.

For backup codes, handle already-used codes, invalid codes, wrong guesses, and two requests attempting to use the same code. For recovery links, check expiration, transaction, purpose, and consumed state.

A new email entered by the requester can serve as a communication contact in an appropriate process, but it does not by itself prove rights to the old account. Circular flows must not be used: entering a new email, receiving a code at that email, and treating that code as sufficient to change the account's recovery channel.

### 5.6. No Eligible Self-Service Path Remains

When no authenticator, backup code, or policy-accepted channel remains, state the realistic options clearly:

- Provide supplementary evidence through another designed path.
- Transition to a review process if supported by the product.
- Terminate with a notice of insufficient grounds for recovery if no suitable path exists.

Do not promise "support will definitely get your account back." A manual process also requires evidence and might fail to verify the requester.

For accounts without a suitable identity basis for matching, asking for identity documents may not resolve ownership. The product needs to pre-define supported paths instead of collecting more sensitive data without a clear verification purpose.

## 6. Suspected Account or Device Compromise Branch

Suspected compromise changes the trust level of evidence. If email is compromised, sending a code to that email can continue empowering the adversary. If a device is compromised, creating a new secret on that device can lead to the new secret being exposed as well.

This branch should scope the incident and choose evidence that does not rely solely on the environment suspected of being affected. When appropriate, users can be guided to continue from another environment and use a method still considered safe per policy.

However, a service typically cannot guarantee a device is clean solely from web request data. The decision tree must work with what is verifiable, without creating a "safe device" label merely because the user clicked a confirmation.

Another principle is avoiding creating a denial-of-service tool. Anyone entering an email and choosing "account compromised" should not automatically gain permission to permanently lock someone else's account or revoke all their credentials.

High-impact actions require matching evidence, conditions, or control mechanisms. The system can still log the report, apply anti-abuse measures, and provide appropriate guidance before granting change permissions.

## 7. Designing UI Without Leaking Account Information

Decision trees often start before the user is signed in. If entering an email causes the UI to display "this account has two passkeys, one TOTP, and a phone number ending in 1234," the journey can become an information disclosure tool.

On the public side, questions can be framed around what the user knows themselves, such as:

- "Can you try another sign-in method?"
- "Do you still have your backup recovery codes?"
- "Do you suspect a channel or device has been compromised?"

There is no need to confirm that such a method actually exists on the account before the requester meets the conditions to view the corresponding information.

| Point in the journey | Illustrative phrasing or handling |
| --- | --- |
| After submitting request via identifier | "If the information matches an account eligible for recovery this way, instructions will be sent." |
| Cannot use current method | Allow returning to choose another path without confirming the account's specific configuration |
| Code or link rejected | Inform that continuation with this evidence is not possible; guide to request a new one or try an appropriate path |
| Request pending review | Display status via an authorized access mechanism, not a publicly guessable case ID |
| Password reset completed | Clearly state the password changed and which remaining sign-in steps are still needed |

Generic wording is not enough if differences in response codes, processing times, retry limits, or auxiliary APIs still reveal account existence. The entire observable behavior of the public surface must be evaluated.

Display account information only according to verified permissions and the needs of the current step. Masking part of an email or phone number does not implicitly make that information safe for public exposure.

## 8. Binding the Decision Tree to Transaction States

Each recovery transaction should have a target account, action, creation time, expiration, policy version, and server-managed state. The states below are only an illustrative application model.

| State | Meaning | Illustrative valid transitions |
| --- | --- | --- |
| Initialized | Transaction has context but no permission to change credentials | Await evidence, expire, or cancel per permission |
| Awaiting evidence | Waiting to complete a verification step | Await review or grant permission if conditions are met |
| Pending review | Transferred to a supported review process | Supplement evidence, approved, rejected, or expired |
| Scoped permission granted | Eligible for a specific action within a time window | Complete action, cancelled, permission revoked, or expired |
| Completed | Change recorded within the granted scope | Do not re-apply change using the same consumed grant |
| Cancelled, expired, or rejected | Transaction can no longer be used to change credentials | Another request may be initiated per policy |

Certain events must be kept distinct:

- Successfully sending an email does not mean successfully verifying email ownership.
- Entering a correct code does not mean the code is sufficient to remove MFA.
- Approval to replace one factor does not mean permission to change all channels.
- Changing a credential successfully does not mean all old sessions have been revoked.
- Enrolling a new authenticator does not prove the initial decision to accept the registrant was right.

### Checks That Must Repeat at Change Execution Time

Before writing the change, the server needs to verify the transaction is still valid, the permission has not been consumed or revoked, the action matches scope, and required conditions remain satisfied.

Grant consumption and credential modification must be handled consistently so two concurrent requests cannot use the same one-time permission. Never merely mark "verified" in the browser and let the modification API run unchecked.

Related tasks such as session revocation and sending notifications need clear processing states. The UI should not claim "all other devices signed out" if the system has not executed or guaranteed it.

## 9. Server-Side Routing Pseudocode

The following pseudocode illustrates branching from verified state. It does not prescribe a universal policy for all products.

~~~text
chooseRecoveryStep(transaction, verifiedState, policy):
    if transaction.isExpiredOrCancelled():
        return END_OR_START_NEW_REQUEST

    if transaction.isCompleted():
        return SHOW_EXISTING_RESULT

    require transaction.accountId is fixed
    require transaction.action is fixed

    incident = verifiedState.incidentContext

    if policy.requiresIncidentHandling(incident):
        applyAllowedIncidentControls(transaction, incident)

    if verifiedState.hasAcceptedAuthenticationFor(transaction.action):
        return AUTHORIZE_SPECIFIC_ACTION

    if policy.hasEligibleRecoveryRoute(
        transaction.action,
        verifiedState.evidence,
        incident
    ):
        return AUTHORIZE_SPECIFIC_ACTION

    if policy.hasAnotherPermittedEvidenceStep(
        transaction.action,
        verifiedState.evidence,
        incident
    ):
        return REQUEST_NEXT_EVIDENCE_WITHOUT_PUBLIC_DISCLOSURE

    if policy.supportsReview(transaction.accountClass, transaction.action):
        return ENTER_CONTROLLED_REVIEW

    return END_WITH_INSUFFICIENT_EVIDENCE
~~~

Here, **verifiedState** is data constructed by the server after validation, not a set of flags sent by the client. A value like "hasBackupCode=true" from the browser can only be a UI choice, not accepted evidence.

When a user wants to switch from "reset password" to "change recovery email," scope must be re-created or re-evaluated against policy. Do not automatically reuse authority from the previous action.

Branches can apply retry limits, waiting periods, and notifications. These controls reduce abuse or create detection opportunities; they do not substitute for missing evidence.

## 10. Handling Journey Segments Prone to Loops

### 10.1. User Does Not Receive the Code

There should be options to check instructions, rate-limited resend, or try another path if policy permits. Do not ask users to confirm secret information via an arbitrary support channel.

The system needs clear rules for old versus new codes: which code remains valid, which deadline applies, and which code is invalidated. Instructions must stay consistent with actual rules to prevent users from unknowingly trying an invalidated code.

The resend path must guard against harassing the contact channel and must not automatically invalidate a valid transaction just because an outsider keeps sending new requests.

### 10.2. User Opens the Link on Another Device

This case should not be treated as fraud by default; switching devices may be intentional to avoid a lost or suspected-compromised device.

However, the binding design of the recovery path must be respected. If the transaction requires a specific context, guide the user on how to continue or re-initiate per policy. Never silently drop bindings just so links always work.

### 10.3. User Opens Multiple Tabs or Clicks Complete Multiple Times

All tabs must rely on the same server state. Once a grant has been consumed, the other tab must not modify credentials a second time using that grant.

Resubmitting an already-completed request can return the existing result if the design allows, but it must not repeat the side effect. Receiving a slow network response does not mean the change has not occurred.

### 10.4. User Returns After Some Time

The transaction may have expired, evidence may no longer be fresh enough, or the risk context may have changed. State clearly which steps must be redone and preserve only what is still permitted to use.

If transaction continuation is allowed, continuation credentials must be protected and properly scoped. A guessable case ID must not become permission to modify an account.

### 10.5. User Wants to Cancel

Cancellation must be a controlled state transition. An unauthenticated public action should not be allowed to cancel every valid transaction of another account.

After cancellation, that transaction's grants can no longer be used. If the change has already completed, a "cancel" button does not automatically revert credentials; handle it through incident response or an appropriate subsequent change.

## 11. Handoff Points to Support or Review

"Contact support" must be a process-governed branch, not an escape hatch from policy.

A clear handoff point needs to specify:

- Which account types and scenarios are supported.
- Which supplementary evidence is needed and the purpose of each item.
- What data agents may view, what they may decide, and which actions require other approvals.
- How users track status without exposing data to others.
- Conditions for approval, rejection, expiration, or requesting more information.
- The scope of permissions granted after approval and how decisions are recorded.

Do not ask users to send passwords, active OTPs, or backup recovery codes to agents over chat to "check for them." If evidence needs to be used, use the verification step designed for it.

An agent knowing plenty of profile details about the requester also does not by itself prove ownership. An adversary may know those details from leaked data or a compromised session.

Waiting periods and notifications to old channels can assist detection, but lack of objection does not mean the request is legitimate. An account owner who has lost access may no longer be receiving notifications.

## 12. Four Illustrative Journeys

### Case A: Forgot Password, Still Has TOTP

An selects forgot password. Under the service's illustrative policy, An receives a link via verified email, sets a new password, and returns to sign in with TOTP.

**Endpoint:** the password is changed; the TOTP requirement remains. If An cannot use TOTP, the journey proceeds to the lost-MFA path rather than automatically removing that factor.

### Case B: Lost Phone, Still Has Security Key

Binh cannot receive TOTP on his lost phone but still has a passkey on another security key. Binh uses that method to authenticate as required, then executes a transaction to replace the lost TOTP.

**Endpoint:** the lost factor is handled per policy; permission to change email is not automatically bundled with it. Sessions on the lost device are handled per incident scope.

### Case C: Passwordless Account, Lost All Passkeys

Chi has no usable passkey remaining and no backup codes. Chi only has a contact email.

If policy does not accept email alone to enroll a new authenticator, the transaction must move to a supported review path or terminate with insufficient evidence. Do not create a password-setting path simply because a forgot-password form already exists in the product.

**Endpoint:** no new access is granted until conditions are met. The journey accurately describes limits instead of promising to recover the account at all costs.

### Case D: Suspected Compromise of Both Email and Device

Dung reports signs of browser control and that email may also have been accessed without authorization. Dung still has a backup code stored separately before the incident.

The system allows trying the backup-code path if policy supports it, validates the code within the transaction, and weighs relevant conditions. It does not treat an email code sent to the same suspected-compromised environment as an independent verification layer.

**Endpoint:** if eligible, grant only the approved permission and handle related credentials and sessions. If insufficient, hold or escalate the request for review; the fact that Dung tried multiple methods does not automatically raise trust.

## 13. Evaluating Journey Quality

A journey can look convenient yet still be wrong if a fallback branch grants overly broad permissions. Conversely, a journey with many checks but no realistic path for someone who lost a device can leave legitimate account owners stranded.

| Perspective | What to observe | How to interpret |
| --- | --- | --- |
| Completion capability | Completion rates by path and access-loss scenario | Helps spot dead-end paths or confusing instructions |
| Abandonment | Steps where users frequently stop | Could be due to missing evidence, delivery failures, or UI; distinguish causes |
| Safety | Signs of unauthorized recovery, unfamiliar authenticators added, or out-of-scope requests | Helps detect fallback branches that weaken policy |
| Support | Escalations to review, wait times, and rejection reasons | Reflects quality of self-service paths and review procedures |
| Operations | Delivery errors, expired evidence, state conflicts, and incomplete revocation jobs | Helps distinguish system errors from policy decisions |
| Accessibility | Can users complete required steps when missing a device or facing interaction constraints? | Viable options are needed while preserving grant conditions |

Measurement must avoid writing tokens, OTPs, backup codes, cookies, and sensitive documents to analytics logs. Event data should be enough to explain paths and decisions under appropriate access controls and retention periods.

Do not optimize solely for click counts or completion rate. If completion rises by letting any email request remove MFA, the tree has altered the account's protection level.

## 14. Tree Design Checklist

A decision tree clear enough for implementation needs to answer the following questions:

- Is the user-selected scenario treated as routing data or grant-authorizing evidence?
- Does any valid sign-in path remain before full recovery is needed?
- What server-verified conditions does each transition edge require?
- Does the evidence depend on the very device or channel suspected of compromise?
- Does the public surface leak account existence, authenticator lists, or contact channels?
- Exactly which action does each path grant, for how long, and how is the grant consumed?
- Is there handling for undelivered codes, expiration, multiple tabs, device switches, or cancellation?
- When evidence is insufficient, how does the system escalate to review or terminate?
- After the change, how are credentials, sessions, notifications, and remaining rights handled?
- Does the user clearly understand which issue was resolved and which sign-in steps remain?

The value of a recovery journey decision tree lies in connecting an access-loss scenario with verifiable evidence and permitted actions. Every branch must lead the user to a clear outcome: proceed with appropriate evidence, perform the exact change, await processing, or conclude there are insufficient grounds for recovery.