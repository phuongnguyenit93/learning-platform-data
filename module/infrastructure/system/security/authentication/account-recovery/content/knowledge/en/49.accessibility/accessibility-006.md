# Alternative verification method

## 1. Why does account recovery need multiple verification paths?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, account recovery is the process that helps the legitimate account owner regain access when they lose their password, MFA, passkey, or authentication device. A flow that works with only one sense, one device, or one input method can leave valid users stuck.

For example, a blind user may be unable to complete a photo-capture step following instructions that appear only on screen. A deaf user cannot complete a phone call that reads a code only by voice. A user with motor impairments may struggle to type into six separate boxes within a short time. Someone who lost their phone may simultaneously lose their authenticator app, SIM, and passkeys stored on that device.

An **alternative verification method** is another path, accepted by recovery policy, to prove control over an account when the original method cannot be used. This path must be both usable by the person and provide sufficient evidence for the requested action.

The goal is not to provide as many fallback buttons as possible. The goal is to create completable recovery paths with clearly designed evidence requirements and granted permissions. If an "I cannot use this method" button leads straight to resetting MFA without appropriate evidence, it becomes an account takeover path.

After this lesson, learners should be able to distinguish changing interaction methods from changing verification evidence; select alternative methods based on risk and accessibility; design tokens, state, and recovery authorization; handle staff-assisted verification; and test both usability and abuse paths.

## 2. Distinguishing interaction support from evidence substitution

Two needs are often conflated into one, yet they have different security impacts.

| Need | Example | Does the evidence change? | How to handle |
| --- | --- | --- | --- |
| Changing how the same evidence is entered | Allowing pasting backup codes, entering via keyboard or assistive tech | No | Keep validation rules and code attempt limits unchanged |
| Changing presentation | Reading instructions with a screen reader, enlarging text | No | Provide equivalent content structure and status |
| Changing proof method | Using a registered security key instead of a lost OTP app | Yes | Evaluate the new method against policy and requested action |
| Escalating to assisted processing | User has no usable self-service method left | Possibly yes | Open a case, define evidence and separate authorization |

Allowing a valid code to be pasted does not make that code less random or remove its single-use property. Conversely, replacing a backup code with a date of birth fundamentally changes evidence quality: a date of birth may already be public or leaked.

Users should not be required to disclose diagnoses, present disability certificates, or explain medical conditions just to use an accessible interface. That information does not prove account ownership. Likewise, stating "I need accessibility support" is not grounds to skip verification.

A useful principle is: **accessibility determines how users interact; evidence policy determines what permissions the system can grant**.

## 3. Choosing methods based on what the user actually still holds

Alternative methods cannot be designed solely around channel names like "email," "SMS," or "support." You must determine when the channel was set up, whether it remains trustworthy, whether it depends on the lost or suspected compromised factor, and what actions it suffices for.

| Method | Conditions to evaluate | Potential accessibility benefits | Security limitations |
| --- | --- | --- | --- |
| Previously issued recovery code | Code is unused, still valid, and belongs to the right account | Can be stored in a password manager, pasted, and entered with assistive tech | Code is a bearer secret; anyone who steals the code can use it |
| Another registered security key or passkey | User still controls an appropriate authenticator; meets flow verification requirements | Can avoid typing OTPs or listening to phone calls | Not all devices are easy to operate; some passkeys share a sync domain or depend on the lost device |
| Previously verified recovery email | Mailbox is still accessible and not suspected of compromise; permitted by policy | Supports many devices and screen readers if content is authored properly | Controlling email does not automatically equal every account authentication level |
| Previously configured SMS or voice call | User still controls the number; SIM swap, forwarding, and channel risks must be evaluated | May help some users who do not use authenticator apps | Not usable for everyone; email and SMS on the same lost phone may fail together |
| Existing device or session | Appropriate additional evidence exists, session remains sufficiently trusted, and policy permits | Reduces device-switching steps in some scenarios | A stolen session cookie must not become a way to automatically replace all authentication factors |
| Assisted identity verification | Defined workflow and evidence aligned with how the account was set up, plus review controls | Allows handling cases that cannot finish via self-service | Time-consuming, carries impersonation and bias risks; cannot guarantee recovery in every case |

This is a design analysis table, not a list of methods every system must enable. A low-risk account and an account with administrative privileges may require different policies. Never assume every method in the table is sufficient to replace MFA or transfer access.

### 3.1. Two channels are not necessarily two independent evidence sources

Suppose both recovery email and SMS codes are read on the phone that was just lost. To the user, those are two items in the UI, but not two truly usable fallback paths. If the phone was unlocked by someone else, both channels may also be compromised together.

Similarly, passkeys on two devices may depend on the same sync account. That does not automatically make them invalid, though it must be considered when evaluating the assumption "lose one place, still have another."

When guiding prior setup, help users understand this dependency. For example: store backup codes somewhere accessible independently of the primary device, or register an additional authenticator suited to their usability needs.

### 3.2. Do not use a newly declared channel to prove itself

A person requesting recovery may enter a new email address to receive updates about their case. Receiving mail at that address only proves they control the new address, not that the old account belongs to them.

Therefore, two concepts must be separated:

- Communication channel with the requester, used for case correspondence within permitted scope.
- Channel or factor already accepted as account recovery evidence.

Changing recovery channels, registering new authenticators, and replacing MFA are sensitive actions. They must be authorized by appropriate verification results; they must not become "preparation" steps prior to verification.

## 4. Designing an accessible and discreet method selector

A screen can begin with a simple prompt: "Choose a way you can use to continue." Method names need clear meaning alongside a short description of what is required, such as "Use a saved recovery code" or "Use a registered security key."

Options must be keyboard-operable, have clear accessible names, follow logical focus order, and not rely solely on color, icons, sound, or drag-and-drop gestures. Avoid requiring users to memorize a long string from an earlier screen before they can continue.

However, the method selector also has account secrecy constraints. If simply entering any email causes the system to return "This account has two security keys and a phone number ending in 1234," the UI has provided extra data to an account enumerator.

The design should distinguish two phases:

1. **Before appropriate evidence exists:** present generic options and neutral responses per policy, limiting disclosure of whether the account exists or which factors are configured.
2. **Within a transaction authorized to disclose needed info:** partially masked details can be shown so the user recognizes the channel, kept to minimal scope.

Masked addresses can still be sensitive data. Partial masking does not replace authorization checks on viewing. Response bodies, error codes, method-listing APIs, redirect behavior, and processing time differences all need review for account enumeration risk.

Example message for the link-request step:

> If the information matches an account and supported recovery method, you will receive instructions. You can also choose another way to continue.

This announcement must still be perceivable by assistive technologies. "Neutral" does not mean staying silent with no feedback, leaving users unsure whether their action was received.

Do not dump the entire security policy into the UI. Users need to know what is required, what the next step is, which options remain to try, and when to contact support.

## 5. Keeping verification policy on the server side

Hiding an option in the UI is not access control. An attacker can call APIs directly to request emails, switch methods, submit evidence, or complete an MFA reset.

On every sensitive operation, the server must re-verify at least the following:

- The transaction belongs to the right account and tenant, if the system is multi-tenant.
- The method is eligible in the current state and is validly configured.
- The evidence is valid, unexpired, unconsumed, and bound to the right purpose.
- The action the user wants to perform is permitted by the evidence level achieved.
- Whether there are signals changing risk or requiring review.
- Whether attempt, resend, and case-creation quotas allow continuing.

A user may switch methods because they cannot operate one, yet that switch must not erase attempt history or infinitely increase the code-guessing budget. Rate-limiting by IP alone is insufficient: many people can share a network, while an attacker can rotate IPs.

A system can combine quotas by account, transaction, action type, and access source. Avoid locking accounts long-term simply because outsiders repeatedly initiate recovery requests. Responses should help the account owner find a way forward without providing information useful for brute-forcing codes.

Signals such as a familiar device or familiar location can assist evaluation. They do not prove identity on their own: cookies can be stolen, devices can be shared, and network addresses can change for legitimate reasons.

## 6. Modeling recovery transactions and granted permissions

Separating request submission, evidence verification, and credential changes helps the system avoid granting permissions too early.

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> AwaitingEvidence: Choose valid method
    AwaitingEvidence --> AwaitingEvidence: Switch method or retry within quota
    AwaitingEvidence --> ReviewRequired: Policy requires review
    AwaitingEvidence --> Verified: Evidence accepted
    ReviewRequired --> Verified: Case approved with proper authority
    ReviewRequired --> Closed: Rejected or case cancelled
    Verified --> Completed: Execute permitted action once
    Requested --> Closed: Expired or cancelled
    AwaitingEvidence --> Closed: Expired or cancelled
    Verified --> Closed: Recovery grant expired or revoked
    Completed --> [*]
    Closed --> [*]
```

`Verified` does not necessarily mean "fully signed in." It may only authorize resetting a password, registering a replacement factor, or proceeding to another verification step. Policy must specify clearly which evidence leads to which permission.

Short-lived recovery authorization can be represented by conceptual attributes:

| Attribute | Meaning |
| --- | --- |
| `accountId`, `tenantId` | Subject and account scope permitted to be modified |
| `attemptId` | Transaction that created the grant |
| `allowedAction` | Specific action, e.g. `RESET_PASSWORD` or `REPLACE_MFA` |
| `evidencePolicy` | Evidence policy satisfied, determined by the server |
| `expiresAt` | Timestamp when the grant expires |
| `consumedAt` or equivalent state | Basis for enforcing single-use authorization |

These attributes are a design model and do not all need to be sent to the browser. If using self-contained tokens, a signature protects integrity but does not automatically create single-use behavior. A server-side mechanism is still needed to detect tokens that have been consumed or revoked.

Do not trust `accountId`, `allowedAction`, or verification levels declared by the client. The server must derive them from trusted state or verify them against that state. A grant issued for resetting a password must not be usable to remove MFA simply because two endpoints accept the same token type.

## 7. Single-use tokens, timing, and input handling

### 7.1. Designing recovery tokens and codes

Recovery tokens must be generated from a cryptographic random source with sufficient unpredictability for their purpose. Do not derive tokens from email addresses, current time, case sequence numbers, or a public identifier.

High-entropy random tokens can be stored as hashes or suitable verification structures to reduce impact if stored data is exposed. Short human-entered codes have a much smaller value space: hashing codes alone does not protect them from exhaustive guessing if stored data is leaked. Appropriate server-side secret protection, attempt limits, lifetimes, and transaction binding are required.

Do not write tokens, OTPs, backup codes, full recovery links, or document contents into operational logs. Pages receiving links must restrict third parties and risks of leaking secrets via URLs, browsing history, telemetry, or referrer headers.

An automated link scan by an email system should not automatically execute credential changes. Sensitive actions require an intentional step and appropriate checks; links containing secrets must not be treated as immediate MFA-change commands upon a GET request.

### 7.2. Supporting assistive-technology-friendly input

For codes the user must enter:

- Allow pasting from password managers or valid storage sources.
- Consider a single clearly labeled input field rather than multiple fields that auto-jump focus.
- Describe format before entry; announce errors in text and associate errors with the input field.
- Only normalize whitespace or separators per a defined format; do not strip arbitrary characters or alter casing when codes are case-sensitive.
- Do not enforce mandatory virtual keyboards or special mouse gestures that break assistive technologies.

A message like "Code is invalid or has expired" can be both neutral and sufficient to let users know to try again or request a new code. There is no need to disclose details such as the code existing for a different account.

### 7.3. Separating reading time from evidence validity

A user who needs extra time to read content does not necessarily need a longer-lived token. You can let them read instructions before generating the challenge, warn before time runs out, request a new code, or go back to choose another method.

For example, an illustrative system gives codes a five-minute lifetime. That number is a product choice in the example, not a mandatory default. When a user requests a new code, the system must apply clear rules to old codes and attempt budgets; resending must not automatically extend infinitely or reset counters.

One design may accept only the newest code for the same challenge. Another design may manage multiple active challenges, though it must control count, lifetime, and consumption. In both cases, the UI needs to state clearly which code to use to prevent users from repeatedly trying the wrong one.

## 8. Completing recovery without creating a takeover window

Checking whether a code is valid and then marking it used in two separate operations can create a concurrency flaw. Two requests arriving close together could both see the token as "unused" and both apply changes.

The pseudocode below expresses the boundary to protect; it is not complete implementation code:

```text
completeRecovery(recoverySecret, requestedAction, replacement):
    validateReplacementFormat(replacement)
    grant = locateGrantUsingProtectedLookup(recoverySecret)

    transaction:
        lockGrantAndRelevantAccountState(grant)
        requireSecretMatches(recoverySecret, grant)
        requireGrantIsActiveAndUnconsumed(grant)
        requireNotExpiredUsingServerTime(grant)
        requireRequestedActionMatchesGrant(requestedAction, grant)
        requireCurrentPolicyStillAllows(grant, account)

        applyAllowedCredentialChange(account, replacement)
        markGrantConsumed(grant)
        invalidateConflictingRecoveryGrants(account)
        advanceAccountSecurityVersionWhenRequired(account)
        recordAuditEventWithoutSecrets()
        enqueueRequiredNotificationsWithoutSecrets()

    return nextPermittedStep()
```

Grant consumption and account state changes must have appropriate atomicity. When components span multiple services, a single local transaction cannot be assumed to protect everything. Idempotency, state transition ordering, and recovery handling must be designed accordingly, ensuring retries do not produce additional effective changes.

If using an account security version to revoke sessions, components accepting sessions must check or enforce that version per design. Simply incrementing a number in the database does not automatically make old access tokens stop working everywhere.

After recovery, the system must also decide:

- Which sessions, refresh tokens, trusted devices, and recovery grants must be invalidated based on incident type.
- Which old factors were lost or suspected of compromise and must be revoked.
- Whether signing in again with new credentials or extra verification is required before sensitive actions.
- How to notify established channels of changes, along with a path to report unauthorized actions.

If allowing new authenticator registration, complete registration checks per that authenticator's protocol before considering it usable. Do not mark a device "verified" merely because the user entered a display name.

Incomplete recovery grants should not allow changing email, deleting alerts, creating API keys, or accessing private data beyond necessary scope. This is especially important during wait periods or pending reviews.

## 9. Designing staff-assisted verification

Support is a useful alternative when self-service is unavailable, yet it needs its own workflow to avoid each agent deciding evidence quality ad hoc.

### 9.1. Evidence must relate to the account

A pseudonymous account registered solely with an email may have no established link to a legal name on an ID document. Receiving a document photo from a requester does not create that link on its own.

Similarly, date of birth, address, security questions, and easily harvested personal details should not be treated as strong evidence simply because the requester answers correctly. Transaction details can assist a defined process, but you must consider the possibility of shared, leaked, or third-party information.

An assisted workflow must predefine acceptable evidence types, verification steps, grantable permission levels, and inconclusive outcomes. Insufficient evidence may result in not being able to recover the account; staff must not bridge that gap by asking for arbitrary information.

### 9.2. Accessible support during review

Not every case must go through live voice or video calls if alternative methods can achieve the verification goal. Text-based communication, scheduled appointments with suitable time allowances, step-by-step guidance, or interpreter support can be offered per policy.

Supporters, interpreters, or companions can help the user understand and operate controls. They do not automatically become account owners or authorized to read account data. If legal representation or delegation mechanisms exist, a separate policy must apply to them.

Collect only necessary data over protected channels, limiting viewing permissions and retention duration. Avoid putting document photos, health conditions, or recovery secrets into general ticketing systems solely for convenience.

### 9.3. Limits on staff authority

Staff should not ask users to send current passwords, active backup codes, or valid verification codes into chat. If the process requires entering secret proof, use a dedicated verification component capable of controlling secret exposure.

Sensitive cases may require a second reviewer, a waiting period, or temporary restrictions on high-value actions. These measures supplement evidence; they do not replace evidence. Waiting longer does not turn an unverified requester into the account owner.

Logs should record the actor, decision, evidence types checked, rationale, and permitted changes, without copying secrets or raw documents into logs. Notifications to the account owner must suffice to detect unauthorized actions without leaking extra information to an unverified requester.

## 10. End-to-end scenario: lost phone, unable to take voice calls

Lan uses a learning platform with an instructor account. She lost her phone containing her OTP app and SIM. She also cannot use voice calls. Previously, she registered an additional security key and saved backup codes in a password manager on her personal computer.

An appropriate flow might unfold as follows:

1. Lan opens the recovery page using a keyboard and assistive technology. Instructions explain general methods without asking her to declare a medical condition.
2. She selects "Use a registered security key." The server checks evidence from the key and policy for replacing the lost factor; the UI does not decide on its own that she has enough authorization.
3. If operating the key is unavailable on the current device, she goes back and chooses recovery codes. Switching methods preserves the transaction and appropriate limits.
4. Lan pastes a backup code. The server verifies the code belongs to the right account, is unused, and is still accepted; it then issues a limited grant to replace the lost factor per policy.
5. She registers and completes verification for a new authenticator. The system revokes the old factor per incident scope, handles sessions requiring revocation, and consumes the recovery grant.
6. The system sends an alert about the change, guides her to save new backup options, and takes Lan to sign in or the next policy-permitted step.

If Lan no longer has a key or backup codes and her email is also accessible only on the lost phone, the UI should allow opening an assisted case. That case must not grant administrative access simply because she provides a new email or explains her situation convincingly.

If recovery email is still independently accessible, the server must still determine what actions it suffices for. Policy might allow partial recovery or require review before replacing MFA on an instructor account with sensitive privileges. This is a decision about evidence and risk, not a penalty for using a more accessible method.

## 11. Common design mistakes

| Mistake | Consequence | Appropriate design direction |
| --- | --- | --- |
| Offering only voice OTP as backup | Users who cannot hear or lost their SIM get stuck | Provide other suitable verification paths and support options |
| All backup methods depend on the same device | Losing one device loses every recovery path | Analyze dependencies when backup options are configured |
| Support button bypasses MFA | Attackers use hardship stories to gain access | Enforce evidence policy at every endpoint and staff workflow |
| Letting a new email be added pre-verification then sending reset links there | Requester creates their own proof source | Separate new contact channels from accepted evidence |
| Blocking code paste or forcing rapid manual copying | Raises barriers for assistive technology users | Allow pasting and improve input handling while keeping server controls |
| Switching methods resets attempt counters | Attackers can guess beyond quotas across multiple paths | Apply cross-method attempt budgets and risk evaluation |
| Only hiding ineligible buttons in the UI | APIs still accept policy-violating methods | Verify eligibility and permissions on the server |
| Separating token check and token consumption | Two requests use one grant concurrently | Synchronize consumption and state transitions |
| Reset finishes yet stolen sessions remain active | Intruder retains access | Enforce session policy and revoke based on incident type |
| Collecting ID documents for every case | Increases privacy risk and may still fail to link to account | Collect purposefully and use evidence suited to the account model |

## 12. Testing alternative methods

Testing must demonstrate two things: legitimate users can complete the flow in a way they can use, and someone lacking sufficient evidence cannot gain access through that path.

| Test group | Scenario | Observable outcome required |
| --- | --- | --- |
| Keyboard and assistive tech | Choose method, enter wrong code, switch method, and complete via keyboard only | Logical focus, clearly named controls, errors and statuses perceived |
| Input handling | Paste valid code, code with allowed separators, malformed code | Valid code processed; normalization does not turn invalid string into different evidence |
| Timing | Read instructions slowly, token expires, request new code | Clear continuation path; expired tokens rejected by server |
| Account enumeration | Use existing and nonexistent identifiers before verification | No policy-violating disclosure via API or UI |
| Method switching | Fail attempts then switch among OTP, backup code, and support | Attempt limits and risk history are not cleared |
| Scope binding | Use password reset grant to call MFA replacement endpoint | Server rejects out-of-scope action |
| Subject binding | Use token from another account or tenant | Server rejects without modifying unrelated state |
| Reuse and concurrency | Send two completion requests with the same token | At most one effective change; retries do not create new grants |
| Post-recovery sessions | Use old session after policy requires revocation | Relevant components enforce revocation per design |
| Manual support | Provide new email, urgent story, or unlinked document | Staff do not grant access without sufficient evidence |

Automated checks can catch some label, structure, or state bugs. Real-world evaluation with keyboards, screen readers, and users with diverse needs remains necessary to uncover sticking points tools do not reflect.

Operationally, you can monitor completion rates, method-switching rates, case handling times, code expiration counts, and rates of requests flagged as abuse. When analyzing, account for differences across method groups and usage contexts; do not optimize completion rates by quietly lowering verification requirements. Telemetry data does not need to contain recovery secrets or user health records.

## 13. Applied exercise

Design two recovery paths for a learning platform: a self-service path for someone who still has backup codes, and an assisted path for someone who has no registered methods remaining.

For each path, identify the evidence checked, method eligibility conditions, maximum granted action, single-use enforcement, expiration points, and handling of old sessions. Then describe how a keyboard or screen reader user completes the steps, including entering an incorrect code and needing to switch methods.

Finally, challenge the design with three unauthorized requests: entering a new email to receive a reset link, switching methods repeatedly after failed attempts, and sending two completion requests concurrently. A sound design must explain both how it helps the account owner proceed and why these requests do not produce unauthorized access.
