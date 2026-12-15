# Purpose and Boundaries of Account Recovery

## 1. Recovering Access Is Also an Authorization Decision

A user loses their phone containing their MFA app and passkey. They still remember their password, but cannot complete sign-in. If the system simply sends an email link and then allows disabling all MFA, the recovery flow has created an access path that can be weaker than the sign-in mechanism it replaces.

Conversely, if the system always requires the exact device that was just lost, legitimate users can be locked out of their accounts permanently. The recovery problem sits between two requirements: helping the account holder regain access and preventing others from exploiting the same process to take over the account.

**Account recovery is the process of re-establishing authentication capability for an existing account when the user can no longer complete the normal authentication method.** Depending on the situation, the process may restore a credential, replace a lost factor, or re-verify account control before allowing registration of a new method.

This lesson belongs to the **Recovery Foundations** chapter, within the scope of designing secure account recovery flows. The focus is on determining what the system is recovering, based on what evidence, and what permissions it is allowed to re-grant. Implementation details for tokens, identity verification, and abuse prevention should continue to be designed based on those boundaries.

After this lesson, you should be able to:

- Distinguish account recovery from backup sign-in, password reset, account unlock, and data recovery.
- Identify assets, evidence, and decision-making authorities in a recovery process.
- Determine the impact of losing a password, MFA, a passkey, or an authentication device.
- Describe completion conditions, session limits, and post-recovery permission boundaries.
- Recognize when a request must be rejected, delayed, or escalated for review.

## 2. What Is Recovered and What Is Not?

### 2.1. Account, Identity, and Credential Are Distinct Concepts

An **account** is a record that the system uses to associate data, permissions, and activity history. A **credential**, such as a password or a passkey key, helps prove access rights. An **authentication factor** is a category of evidence such as something the user knows, something they possess, or a biometric characteristic.

A device is a place where multiple credentials may be stored or used. Therefore, losing one device can simultaneously remove multiple access paths. A password, email, and OTP app all residing on one phone do not create three independent backup paths when that phone is lost or compromised.

**Real-world identity** and **account control** are also not identical. Knowing a name, date of birth, or address, or holding an identity document bearing a user's name, does not automatically prove ownership of a specific account. If a service did not establish a reliable link between a verified identity and the account beforehand, inspecting documents at recovery time may not close this gap.

In a service that allows pseudonyms, requiring users to provide government ID documents may both collect unnecessary data and fail to produce sufficiently strong evidence linking them to the account. Evidence must be chosen to match the service's account model and risk profile.

### 2.2. Processes That Are Easily Confused

| Process | Typical Situation | What Must Be Clarified |
| --- | --- | --- |
| Sign in with an alternative method | Phone is lost, but a registered security key remains | May still be normal authentication under policy, without needing recovery |
| Password change | User currently has access and wants to change their password | Sensitive action requiring re-authentication per policy; not implicitly a forgotten password |
| Password reset | User forgets their password and uses accepted evidence to set a new one | Handles password only; does not automatically remove MFA or change email |
| MFA recovery | Loss of ability to use a registered MFA factor | Requires proving control through another sufficiently trustworthy path before replacing the factor |
| Passkey access recovery | No usable passkey remains available | First determine whether another passkey or sync provider recovery option exists |
| Account unlock | Account is locked due to failed sign-in attempts or risk controls | Removing a lock does not mean re-issuing credentials or ignoring the reason for the lock |
| Compromised account handling | Attacker may have changed email, factors, and sessions | Requires handling control disputes and signs of intrusion, not just resetting the password |
| Data recovery | Restoring deleted files or backups | A data problem; does not replace proving account access rights |
| Business role recovery | Requesting restoration of an admin role or approval permission | Belongs to authorization and governance; regaining sign-in does not automatically re-grant roles |

A product may place multiple actions on the same "Cannot sign in" screen. However, the server side must still clearly distinguish each request type and the permissions it is allowed to generate.

For example, a request approved for resetting a password is not sufficient to change the recovery email address. The two actions affect different assets and must be controlled separately.

## 3. Security Objectives of a Recovery Flow

### 3.1. Availability: The Account Holder Has a Practical Path Back

A system is only secure on paper if legitimate users frequently cannot complete the process. The design must account for real-world events: replacing a phone, losing a SIM, damaging a security key, forgetting a password, or losing access to an old email.

Availability is prepared in advance through appropriate backup methods: adding another key, setting up a verified recovery channel, storing backup codes securely, or designating authorized administrators within an organization. If every method depends on the same device, a failure of that device can eliminate all backup options.

Without sufficient evidence, the system may be unable to recover the account. This is a limitation that must be clearly defined and communicated upfront, especially for anonymous accounts or accounts using keys for which the service retains no recovery capability.

### 3.2. Integrity: Only the Rightful Principal Regains Control

An attacker can initiate a request identical to a real user's. Knowing an email address, username, or telling a convincing story is not sufficient grounds to grant access.

The process must specifically define:

- What evidence is accepted for the account type and requested action.
- How that evidence was bound to the account.
- Whether the evidence remains trustworthy when a device, email, or phone number is suspected of compromise.
- Which permissions are granted after successful checks and which still require additional verification.

The number of steps does not itself determine trustworthiness. Three questions based on public data can be weaker than a single properly registered and protected backup method.

### 3.3. Confidentiality: Do Not Turn Recovery into a Data Enumeration Tool

A recovery flow can inadvertently disclose whether an account exists, a backup email address, a phone number, or part of the security state. Messages and displayed data must be designed to match the current authentication level.

For example, at an unauthenticated step, a message like "If the information matches an account, we will send instructions" helps avoid directly confirming account existence. However, identical wording is not enough if differences in response timing or other behaviors still allow enumeration. Preventing account enumeration is a requirement for the entire flow, not just UI text.

Tokens, backup codes, and recovery links are all sensitive data. Do not include them in application logs, analytics tools, or unnecessary support content.

### 3.4. Abuse Prevention and Traceability

Someone does not need to take over an account to cause harm by sending bulk recovery emails, locking a victim's account, or overloading support teams. Rate limiting must consider multiple signals such as target account, request source, and overall behavior; limiting by IP alone is usually insufficient.

The system must record events such as request creation, evidence verification, approval, factor replacement, session revocation, and failures. Logs need to be sufficient for investigation without containing reusable secrets. Operational data must follow defined access controls and retention periods.

## 4. Loss-of-Access Scenarios That Must Be Separated

| Scenario | First Question | Boundary to Maintain |
| --- | --- | --- |
| Forgot password, MFA still usable | What evidence is sufficient to allow setting a new password? | Resetting a password does not implicitly waive the MFA requirement |
| Has password, lost OTP app | Is there another factor or suitable backup code? | A correct password does not automatically permit removing the second factor |
| Lost device with passkey | Is there another registered passkey or usable synced copy? | Losing one device does not mean all passkeys are lost |
| Only passkey is bound to the lost device | Was a backup method configured beforehand? | The service cannot reconstruct a private key solely from an email or username |
| Lost both phone and email access | Is there any verification path independent of the two lost assets? | Do not require final evidence that depends back on that same device or email |
| Device stolen, active session remains | Could the device and its sessions still be used? | Consider invalidating related credentials and sessions, not just adding a new factor |
| Email and MFA were changed by someone else | Is this an account takeover incident? | A newly changed channel may belong to the attacker; do not treat it as trustworthy evidence by default |

With synced passkeys, regaining use of the passkey may depend on the sync provider's recovery process. With device-bound passkeys, another registered credential or the service's own recovery process may be required. The service must accurately understand the model it supports, rather than promising that all passkeys recover the same way.

Backup codes must also be understood according to policy. Some systems use backup codes to substitute for an MFA step, while others reserve codes for a separate recovery process. Possessing a code does not automatically grant permission to bypass all remaining verification steps.

## 5. Trust Boundaries: Who Proves What to Whom?

A process typically spans multiple components: an unauthenticated browser, a recovery service, an account store, an email or SMS provider, support staff, and a session management system. No component should be granted authority greater than what it actually verifies.

```mermaid
flowchart TD
    U[Unauthenticated requester] --> R[Recovery service]
    R --> P[Check evidence and risk policy]
    C[Registered channel or method] --> P
    H[Authorized support if applicable] --> P
    P --> D{Eligible for specific action?}
    D -->|Not enough| N[Reject, wait, or review]
    D -->|Enough| A[Allow limited recovery action]
    A --> K[Enroll or replace credential]
    K --> S[Apply session and permission policy]
    S --> E[Notify and log event]
```

The diagram describes responsibilities; it does not mandate that every product must have all components or a manual review step.

### 5.1. An Unauthenticated Browser Does Not Decide Permissions

The server must independently verify the target account, request purpose, expiration, usage state, and policy conditions. Hidden form fields or parameters sent by the browser are not grounds to switch the target account or escalate the action's permissions.

If a token only permits resetting the password for account A, modifying a parameter to account B must have no effect. Nor may that token be used to invoke a disable-MFA function if that purpose was not authorized.

### 5.2. Controlling a Channel Only Proves Part of the Picture

Receiving a code via email shows that the requester is currently able to receive codes on that channel, within the reliability limits of the channel and delivery process. It does not prove that the password, device, and entire account are safe.

A newly entered address or phone number provided by the requester may be a contact point, but is not yet evidence of account control. Do not allow adding a new channel and then using that same channel to validate a request to replace old factors.

Notifications to an old channel are useful for detecting unauthorized changes, but "notification sent" does not mean the user confirmed it. If there is a feature to report or block a change, that feature must also be rate-limited to avoid being abused to lock accounts.

### 5.3. Support Teams Are Not a Default Backdoor

Support staff should only perform actions within a process that has clear rules: accepted evidence, approval authority, escalation cases, and decision logs. For high-privilege accounts, additional controls or independent approval may be required under the organizational model.

Purchase history, screenshots, or knowledge of account details can serve as supporting context for evaluation, but they can be leaked or forged. They should not be turned into authentication secrets simply because staff find them familiar.

### 5.4. Dependent Services Have Their Own Scope of Responsibility

If an application uses federated sign-in via an identity provider, recovering credentials at that provider typically belongs to their process. The application remains responsible for account linking, local sessions, and in-app permissions.

Do not create a new local password ad hoc just to help users bypass an identity provider outage without an explicit design and policy for that access path. Doing so can silently introduce an additional sign-in path outside original controls.

## 6. Permission Boundaries Across the Request Lifecycle

### 6.1. A Recovery Request Is Not Yet Recovery Permission

Knowing an account identifier is only enough to initiate a process if policy allows it. Creating a request must not automatically remove MFA, lock all sessions, or modify email, because an attacker could initiate the request on a victim's behalf.

A conceptual state model might include:

```text
REQUESTED
    → VERIFYING
    → AUTHORIZED_TO_EXECUTE
    → COMPLETED

Other terminal branches: EXPIRED, CANCELLED, REJECTED.
```

Each state transition must have server-checked conditions. The fact that a user has opened the new-password entry page does not mean the request satisfies completion requirements.

### 6.2. A Recovery Token Is a Narrowly Scoped Capability

A recovery token or code must be scoped to an account, purpose, and time window; practically unpredictable; and single-use as enforced by the system. If a token is only intended to change a password, that token is not a full sign-in session.

The "single-use" property must be enforced where the state change is decided. Two concurrent requests must not both use the same capability to complete two independent actions. Storage and concurrency details belong to implementation, but this security requirement must appear right in the specification.

Multi-step flows must also avoid half-finished states, such as disabling the old factor before successfully registering the new one. The point at which changes are committed and how failures are handled must be defined.

### 6.3. Completing Recovery Does Not Implicitly Grant Full Permissions

A flow may create a restricted session to register a new method, require signing in again, or grant a session after all conditions are met. Whichever choice is made must be clearly specified and enforced on the server side.

For example, a recovery session might only be usable to enroll a new MFA factor. It must not call APIs to export data, create API keys, or transfer administrative roles before corresponding conditions are met. Hiding buttons in the UI does not create this boundary; the relevant APIs must enforce permissions.

For high-impact actions, policy may require step-up authentication, a waiting period, or review. There is no single fixed waiting period suitable for all accounts. It must be determined based on risk, asset value, and user support capabilities.

### 6.4. Changing Credentials and Handling Sessions Are Two Separate Tasks

Changing a password does not guarantee that all issued sessions become invalid. Revoking refresh tokens also does not necessarily invalidate unexpired access tokens immediately. The outcome depends on the system's actual verification and revocation mechanisms.

The design must clearly decide:

- Which sessions are kept and which must be revoked, especially on lost or suspected compromised devices.
- How remembered-device cookies, long-lived tokens, and related credentials are handled.
- Whether the session performing recovery is promoted to a normal session or must sign in again.
- How long the system takes to enforce revocation across different components.

Do not announce "all devices have been signed out" if server-side mechanisms still allow some tokens to operate. Promises to users must accurately reflect the scope and enforcement latency.

## 7. Assessing Risk Without Equating Signals with Evidence

Risk assessment helps choose which requests can be handled automatically, which need additional steps, and which must stop. It does not itself replace evidence of account control.

| Information Group | Examples | Reasonable Use |
| --- | --- | --- |
| Assets to protect | Personal account, admin account, access to sensitive data | Determine requirements and post-recovery permissions commensurate with impact |
| Established evidence | Usable key, backup code, verified recovery channel | Verify according to defined policy, considering compromise or shared dependencies |
| Contextual signals | Familiar device, familiar network, unusual timing | Adjust checks or route to review; do not treat a familiar IP as sufficient proof of ownership |
| Recent changes | Recent email change, recent factor addition, multiple failed requests | Check whether the account or channel may be under takeover |
| Post-completion impact | Ability to create API keys, change payout destination, grant admin roles | Apply limits and extra checks for sensitive actions |

Seeing a requester use a new device is not enough to conclude fraud, because losing a device is a normal recovery scenario. Conversely, a familiar device can also be in an attacker's hands. Signals must be interpreted in context and leave a viable path for legitimate users.

## 8. End-to-End Example: Losing a Phone Containing Multiple Authentication Methods

### 8.1. Context

Lan has an account on a work application. The account uses a password and OTP. Lan's phone simultaneously holds the OTP app, an email session, and a registered passkey. Lan loses the phone but still remembers her password. Previously, Lan saved backup codes in a separate location.

The business requirement is to help Lan regain sign-in capability while limiting the ability of whoever holds the phone to continue accessing the account. There is not yet enough information to confirm whether the phone was unlocked or the email was compromised.

### 8.2. Determining the Scope of Handling

1. **Check remaining usable sign-in paths.** If another registered key remains, Lan can use it under sign-in policy. If using a backup code, the system must know whether that code substitutes for the OTP step or authorizes a separate recovery process.
2. **Verify via established paths.** The password and backup code are checked under policy. Lan entering a new phone number only provides a new contact point, not enough to receive recovery permissions.
3. **Limit permissions of the recovery step.** When eligible, Lan is allowed to replace the lost method and enroll a new method. Permission to change admin roles or export all data does not arise merely because this operation succeeds.
4. **Handle potentially exposed assets.** The system allows identifying and invalidating related credentials, sessions, or devices within the scope it manages. Screen locks, SIMs, and email sessions belong to other systems and must be handled through those systems.
5. **Commit state and notify.** Used backup codes cannot be reused. If policy requires issuing a new set of codes, the old set must be handled accordingly. The system logs the change, sends appropriate notifications, and clearly states what was revoked.

### 8.3. If Lan No Longer Has Backup Codes

Do not automatically downgrade the requirement to "remembering the password is enough to disable OTP." Other recovery paths designed for this account type must be considered, such as an organization admin process or appropriate verification and review.

If no sufficiently trustworthy evidence exists, the outcome may be that recovery is not possible. Support staff should not invent ad hoc exceptions simply because the requester is in a hurry. Exceptions, if supported by the product, must be a defined process with clear authority and decision audit trails.

### 8.4. What the Service Cannot Guarantee on the User's Behalf

The application can disable a registered passkey within the scope of its own account, but it cannot therefore claim to have deleted every copy of the key on devices or sync providers. Similarly, revoking application sessions does not mean revoking email sessions. These are boundaries of responsibility that must be clearly explained.

## 9. Design Flaws That Break Recovery Boundaries

| Flaw | Why It Is Dangerous | Principle to Fix |
| --- | --- | --- |
| Resetting password also disables MFA | One channel can become a bypass for all factors | Separate purposes and require evidence for each change |
| Allowing email change first, then sending code to new email | Requester manufactures evidence for themselves | Prove control before trusting a new channel |
| Using public personal questions as primary evidence | Answers can be found or guessed | Choose suitable evidence instead of relying on easily exposed identifying details |
| Treating a recovery token as a full access token | Anyone with the link receives permissions beyond necessary scope | Scope permissions by account, purpose, time, and state |
| Removing old factors as soon as someone submits a request | Attacker can cause loss of access for the victim | Commit changes only after eligibility conditions are met |
| Protecting only the UI while ignoring APIs and support tools | Paths manipulating the same data have weaker checks | Enforce consistent policy where changes are executed |
| Keeping all sessions after a device-loss incident | Old device or session may still continue accessing | Apply revocation policy matching the incident type |
| Support staff arbitrarily disabling MFA without rules | Social engineering can bypass all technical controls | Restrict permissions, standardize evidence, and log decisions |
| Collecting as much personal data as possible | Increases sensitive data without necessarily increasing trust | Collect only necessary data with verification value |

## 10. How to Write a Scope Specification for a Recovery Flow

Before choosing UI screens or token lifetimes, describe the flow using verifiable statements. The example below illustrates a hypothetical policy, not a default configuration for every service:

> A user with a valid password and an unused backup code is permitted to replace a lost OTP method. Granted permission is strictly for enrolling a new OTP. The process checks and consumes the code using a mechanism that prevents reuse, handles sessions according to the lost-device policy, and requires completing authentication before granting normal permissions.

A foundational specification should answer the following questions:

| Area | Questions to Answer |
| --- | --- |
| Input incident | What did the user lose and what do they still have? Is account takeover suspected? |
| Target | Which account, belonging to which organization, with what sensitive permissions or data? |
| Evidence | What evidence is accepted? How was it bound to the account? |
| Dependencies | Which email, phone number, device, or identity provider is involved? |
| Granted permissions | Allowed to change password, replace factor, add passkey, or only enter a restricted session? |
| Terminal conditions | When does the change take effect? When does the request expire, get cancelled, or get rejected? |
| Old sessions and credentials | What is revoked? What are the enforcement timing and scope? |
| Abuse | How to limit account enumeration, bulk sending, and user lockouts? |
| Traceability | Which events are logged, who is notified, and how is secret logging avoided? |
| Support boundaries | When evidence is lacking, who has authority to handle it and when is recovery impossible? |

Quality is not measured solely by completion rate. One must look simultaneously at legitimate users rejected, time to regain access, support load, abuse behavior, and takeover incidents through the recovery path. Increasing success rates by skipping critical checks can make operational metrics look better while reducing actual security.

## 11. Self-Check Comprehension

### Scenario 1: Password Reset Link

A user opens a password reset link sent via email. The account has MFA enabled. Should the system automatically disable MFA so the user can get in immediately?

**Suggested Answer:** Do not infer permission to disable MFA from permission to reset a password. Apply the MFA policy or route into an MFA replacement process with corresponding evidence. If the product intends to use email as evidence for a broader scope, the policy must explicitly define the security impact of that choice.

### Scenario 2: Lost Phone with a Passkey

A user loses their phone, but still has a security key registered with the service. Is it always necessary to open an account recovery request?

**Suggested Answer:** Not necessarily. If the remaining key satisfies the sign-in policy, the user can authenticate using that method. Afterward, removing the lost device's credential is a security management operation that must be appropriately controlled.

### Scenario 3: Support Reset the Password

A support agent reports that the account is now secure because a new password was created. The lost phone still holds an active login session. Is that conclusion well-founded?

**Suggested Answer:** Not sufficient. One must know how sessions, tokens, and other credentials were handled. Changing a password only proves that one change was executed; post-incident security depends on the entire remaining control surface.

### Scenario 4: Requester Knows Extensive Personal Information

A caller provides the correct full name, date of birth, and billing address, and then asks to transfer the account to a new email. Is that data sufficient to proceed?

**Suggested Answer:** Not implicitly sufficient. Evidence policy, data sources, and how the requester links to the account must be determined. Information that could be leaked should not be treated as an authentication secret. A new email whose control over the account has not been verified is merely a contact point provided by the requester.

## 12. Principles to Remember

- Recovery is a path to re-grant access and must be treated as part of the authentication surface.
- Every request must clearly specify which capability is being recovered, what evidence is sufficient, and what permissions are granted.
- Losing a device, losing one factor, and suspected account takeover are distinct situations requiring different handling.
- Contact channels, risk signals, and identifying information are not automatically proof of account ownership.
- Recovery tokens must have a narrow scope; changing credentials must be accompanied by clear decisions on subsequent sessions and permissions.
- A secure outcome may be rejection or inability to recover when reliable evidence is lacking.
