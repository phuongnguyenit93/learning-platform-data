# Factor Strength Ordering in Account Recovery Policy

In the **Recovery Policy** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, **factor strength ordering** is how a policy determines which evidence is trustworthy enough to authorize each account recovery action. It is part of designing secure recovery flows when users lose a password, MFA, passkey, or authentication device.

The issue is not simply picking the “strongest” method. Policy must answer: which evidence does the user still retain, could that evidence have been compromised, and what privileges is it permitted to grant? A code sent via email may be suitable for initiating a request yet insufficient for removing all MFA. A registered security key may be strong evidence, yet account modification privileges must still be scoped to the specific transaction.

The goal is to prevent a weak recovery path from becoming a way to bypass strong authentication mechanisms, while still providing practical handling for users who have lost primary methods.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish authentication factors, recovery evidence, and risk-evaluation signals.
- Compare methods across multiple properties rather than relying solely on technology names.
- Explain why two pieces of evidence can fail together even when collected across two different UI screens.
- Build appropriate priority orderings per action: changing passwords, replacing contact channels, removing MFA, or enrolling new passkeys.
- Design limited-privilege recovery paths when users no longer hold strong evidence.
- Translate trust decisions into server-side checks and auditable transaction states.

## 2. Distinguishing Three Types of Policy Inputs

### 2.1. Authentication Factors

An authentication factor is the basis used to verify a signing-in user, such as a secret the user knows or a device the user controls. A specific method may combine multiple components.

For example, using a passkey may require local user verification via PIN or biometrics, depending on configuration. That does not mean the server received two independent pieces of recovery evidence. The server must rely on protocol outcomes and actually verified properties, rather than counting how many screens the user passed through.

Biometrics used to unlock an authenticator also do not automatically become independent remote evidence that the requester owns the account profile.

### 2.2. Recovery Evidence

Recovery evidence is data or a verification outcome accepted by policy to regain access. It can come from:

- An active authenticator previously bound to the account.
- Pre-issued backup recovery codes generated prior to the incident.
- Control over a previously verified recovery channel.
- An identity verification workflow with an appropriate matching basis.
- A combination of evidence permitted by policy.

Not all recovery evidence is equivalent to a normal sign-in factor. For instance, a support-assisted recovery path may involve multiple business checks and human controls; that entire workflow should not be labeled a “strong factor” merely because it has many steps.

### 2.3. Risk Signals

IP address, approximate location, device recognition cookies, login history, or user interaction patterns can help evaluate context. These signals are generally insufficient to independently verify account ownership.

| Input | Can Help Conclude | Should Not Automatically Infer |
| --- | --- | --- |
| One-time code sent to verified email | Requester is currently able to receive or use info from that email | Email is definitely uncompromised or recipient is definitely the account owner |
| Registered passkey, verified per protocol | Requester authenticated using a credential accepted by the account | All other recovery channels are safe or all sensitive changes are allowed |
| Device recognition cookie | Request correlates with a previously recognized browser context | Device is clean or current operator is the account owner |
| Matching profile information | Requester knows the corresponding information | Information is secret and was never leaked |
| Document checked in an appropriate workflow | Additional identity basis within the workflow's scope | Person automatically has rights to every account sharing that name |

Key rule: **favorable signals do not replace mandatory evidence**. A familiar IP address does not make an expired recovery code valid.

## 3. Strength Must Be Tied to Properties and Assumptions

No single ordering is universally right for every product. Each method must be described by verifiable properties and the assumptions it relies upon.

| Property | Question to Ask | Meaning for Recovery |
| --- | --- | --- |
| Prior binding to account | When was the method registered and verified? | A channel newly entered by the requester does not prove ownership of the account |
| Guess resistance | Is the secret hard enough to guess and are attempts rate-limited? | Short codes need brute-force controls; long secrets still need storage protection |
| Phishing resistance | Can the user be tricked into handing the evidence to another party? | Passwords, OTPs, or backup codes can be relayed through fake interfaces |
| Replay resistance | Can old evidence be reused? | Requires expiration, challenge, consumption state, or equivalent mechanism |
| Service binding | Is the evidence bound to the exact relying party? | Reduces risk of using evidence captured elsewhere to authenticate here |
| Action binding | Exactly which change does the verification outcome permit? | Verifying to change password does not grant email change and MFA removal |
| Environmental dependency | Which device, email, or sync account must remain secure? | Multiple pieces of evidence may be affected by the same compromise |
| Revocability | Can it be invalidated if suspected compromised? | Suspected compromised evidence must be handled in transaction state |
| Auditability | Can we trace which evidence was used and under which policy version? | Enables explanation, investigation, and post-recovery remediation |

A method may be strong on one property yet weak on another. Random, long, offline-stored backup codes may be hard to guess and independent of phone numbers. However, if entered into a spoofed page, the code can still be leaked.

Conversely, replay resistance does not imply phishing resistance. A strictly single-use OTP can still be used by an adversary before the account owner uses it.

## 4. Comparing Common Types of Evidence

The table below is a basis for policy discussion, not a mandatory ranking for every system.

| Evidence or Method | Points That May Increase Confidence | Conditions and Limits to Consider |
| --- | --- | --- |
| Pre-registered authenticator using phishing-resistant protocol | Bound to service and challenge when protocol is properly implemented | Must verify account, credential, verification outcome, and suspected compromise state; does not grant all privileges |
| Registered synced passkey | Carries passkey protocol protections and convenience when losing one device | Must consider sync account, linked devices, and ecosystem recovery paths; do not assume private keys cannot be exported |
| Backup recovery codes | Can be random, single-use, and stored separately from primary device | A secret that can be copied; loses independence if stored in the same compromised environment |
| Code from registered TOTP app | Proves ability to generate codes from the corresponding secret within an accepted window | Not inherently phishing-resistant; copied secret or backups can produce identical codes |
| Link or code via verified email | Uses a channel with a pre-existing relationship to the account | Depends on email security and email recovery path; email left signed in on a lost device may lose independence |
| Code via verified phone number | Can reach users who lost their primary authenticator | Must consider number recycling, SIM/number hijacking, and message interception; do not assume equal assurance to phishing-resistant authenticators |
| Current password | Can supplement evidence when user only lost a second factor | May already be leaked; do not use as sole evidence if incident involves password compromise |
| Identity verification workflow | Can assist when all self-service methods are lost | Depends on existing anchor data, check quality, fraud, and handler permissions; not equally suitable for all account types |
| Familiar device or network | Useful to tune risk evaluation | A contextual signal; familiar devices can also be compromised |
| Personal questions, public info | Can help locate cases or understand request context | Should not be the sole basis for re-granting sensitive privileges as it can be known, guessed, or harvested |

### Do Not Infer Strength Solely from Method Name

The following conclusions all lack necessary qualifiers:

- “With passkeys, every recovery request is secure.”
- “Email is always weaker than every backup code.”
- “Hardware-backed means no transaction checks are needed.”
- “Support looked at an ID document, so the entire policy can be skipped.”
- “The user completed three steps, so there must be three independent factors.”

Compare actual configuration, enrollment method, current status, and the action to be authorized. When there is no basis to verify a property, do not record that property as guaranteed.

## 5. Ordering by Action, Not a Single Universal Number

Start from the action to be protected, then select evidence. The greater the privilege change, the more severe the consequence of mistaken acceptance.

For example, changing a password while keeping existing MFA requirements intact differs from removing MFA and creating a full sign-in session. The same evidence may suffice for the first action yet fail for the second.

| Action | Consequences to Consider | Example Policy Direction |
| --- | --- | --- |
| Initiate recovery request | Harassment, account enumeration, creating many transactions | May allow initiation with abuse controls; grant no login privileges |
| Reset password, preserving existing MFA | Adversary replaces one credential without bypassing all login requirements | May use verified channel if policy permits; outcome grants only password-change scope |
| Remove or replace an MFA factor | Adversary can eliminate a barrier blocking access | Prefer remaining authenticators or evidence sets designed specifically for lost MFA |
| Add new passkey after losing all authenticators | Adversary can establish persistent access | Requires an approved recovery workflow for this scenario, with corresponding scope and controls |
| Change recovery email | Adversary can redirect future recoveries to their channel | Do not use the new email itself as sole evidence; require pre-change anchors |
| Privileged account recovery | New privileges may impact many other users or systems | May require separate workflow, independent approval, and restricted initial privileges |

These are design examples, not a generic configuration to copy into every service.

### A Conditional Ordering

Policy can be expressed as:

> For replacing MFA, evidence A is preferred over evidence B when A satisfies the mandatory properties for the action in the current context, whereas B lacks at least one of those properties.

This yields a **conditional** ordering. Two methods may be incomparable directly: one depends less on carriers, the other has better auditability, yet both require supplementary controls for a given action.

If the system uses risk scoring, scores should only support decisions already permitted by policy. Summing favorable signals must not turn a method lacking mandatory properties into an eligible one.

## 6. Independence Matters More Than Evidence Count

Suppose policy accepts “password + email code.” If email is open on a malware-infected machine and the password is also stolen from that machine, both inputs can fall to a single adversary.

Similarly, “TOTP + backup codes” are not necessarily independent if both the TOTP secret and backup codes are stored in the same compromised vault.

~~~mermaid
flowchart TD
    A[Underlying device or account compromised] --> B[Access email]
    A --> C[Access backup code copy]
    B --> D[Two pieces of evidence share a single point of failure]
    C --> D
    D --> E[Do not automatically treat as two independent layers]
~~~

When determining whether a combination is strong enough, ask:

1. Which device do both pieces of evidence depend on?
2. Do they depend on the same email account or sync account?
3. Can one recovery path reset the other?
4. Does the reported incident invalidate trust in both?
5. Was either piece of evidence newly added after the suspected compromise time?

Independence must be evaluated against the threat model. Two different devices may still depend on one sync account; conversely, do not assume every method on the same device shares identical protection.

A long-established channel is useful data, yet longevity alone does not prove the channel is uncompromised. A newly added channel also does not become a trusted anchor merely because the user received a code on it.

## 7. From Strength Comparison to Enforceable Policy

A policy-building workflow can follow six steps.

### Step 1: List Actions and Consequences

Separate privileges clearly: password reset, TOTP removal, passkey addition, email replacement, session revocation, and new session issuance. Avoid a single generic “recovered” privilege enabling everything.

### Step 2: Define Loss Scenarios

Examples: forgot password only, lost phone but still holds security key, lost all authenticators, suspected device compromise, or suspected email compromise. These scenarios alter which evidence remains usable.

Not every claim by a requester must be taken as verified fact. However, a report of potential compromise must enter evaluation rather than continuing to rely solely on the method reported compromised.

### Step 3: Specify Mandatory Properties

For each action, document that evidence must be previously bound to the account, valid, unconsumed, and properly scoped. Add independence or approval requirements where needed.

### Step 4: Specify Permitted Paths

Define acceptable combinations and paths requiring review escalation. Do not let the UI pick the shortest path while the server checks only “a valid code was provided.”

Fallback paths must be evaluated alongside primary paths. If an account uses a strong authenticator yet can be fully reset using public information alone, the authenticator's protections do not protect that recovery path.

### Step 5: Restrict Privileges After Each Path

A recovery path with limited confidence may only create a pending transaction, allow supplementing evidence, or perform one specific action. Do not automatically grant authority to change all contact channels.

If the product decides to accept a lower-assurance path to avoid permanent account loss, that must be an explicitly documented risk decision with matching privileges and controls.

### Step 6: Record Version and Accountability

Store policy version, evidence type, verification timestamp, granted action, and decision rationale. For manual support, record the handler and approver when workflow requires.

Do not store full tokens, OTPs, backup codes, cookies, or sensitive documents in logs merely for audit convenience. Retain minimum necessary data per service policy.

## 8. Decision Matrix Example

Suppose a consumer service supports passwords, TOTP, passkeys, and backup codes. The service selects the following illustrative policy:

| Context | Remaining Evidence | Illustrative Decision | Restrictions |
| --- | --- | --- | --- |
| Forgot password, holds TOTP | Verified email channel for password reset | Allow password change via single-use transaction | Subsequent login still requires TOTP; do not auto-remove MFA |
| Lost phone, holds passkey on another key | Re-authenticate with registered passkey | Allow transaction to replace lost factor per policy | Re-verify for exact action; do not change email simultaneously |
| Lost TOTP, holds backup codes | Valid, unused backup code not suspected compromised | Allow product-defined TOTP replacement path | Consume code and scope privilege to that transaction |
| Reported email compromised | Only codes sent to that same email | Insufficient for sensitive changes | Require alternate path; do not add familiar-device points to waive checks |
| Lost all authenticators and backup codes | Contact channel intact, lacks self-service evidence | Route to separate workflow if service supports one | Do not issue full session or allow self-enrolling authenticators |
| Privileged account lost all factors | Request via internal support | Apply privileged account recovery policy | Do not automatically inherit consumer-account recovery paths |

This matrix does not claim backup codes always suffice to replace TOTP in every product. It illustrates a choice that must be explicitly recorded: which evidence, which scenario, which privilege, and which limits.

For systems that do not collect or lack prior identity anchors, requesting ID documents may not resolve who owns an account. A service must decide upfront whether it offers an identity-verification path rather than ad-hoc collecting sensitive data when support hits hard cases.

## 9. Server-Side Enforcement

Strength ordering has no effect if it exists only in documentation or the UI. The server must enforce path conditions at every authorization step.

Below is pseudocode for decision structure, not a universal scoring algorithm:

~~~text
evaluateRecovery(transaction, requestedAction, currentContext):
    policy = loadPolicy(transaction.policyVersion)

    require transaction.accountId is fixed
    require transaction.action == requestedAction
    require transaction is active and not expired
    require transaction has not been completed or cancelled

    evidence = loadVerifiedEvidence(transaction.id)

    require every accepted item:
        is bound to this account and transaction
        is valid for the requested action
        is still fresh under policy
        is not revoked or already consumed

    route = policy.findEligibleRoute(
        action = requestedAction,
        accountClass = currentContext.accountClass,
        evidence = evidence,
        incidentContext = currentContext.incidentContext,
        dependencies = evidence.dependencyInformation
    )

    if route is absent:
        return REQUIRE_MORE_EVIDENCE_OR_REVIEW

    if currentContext requires unresolved review:
        return PENDING_REVIEW

    return AUTHORIZE_LIMITED_ACTION(
        transactionId = transaction.id,
        action = requestedAction,
        expiresAt = policy.authorizationExpiry(route)
    )
~~~

Implementation points to clarify:

- Verified evidence must be stored in server-managed state; never trust client-submitted fields like “factorStrength=high”.
- Action scope must be bound to the transaction. Never use verification from a password reset to call an MFA-removal API.
- If the action must change, authorization must be re-evaluated accordingly.
- Evidence lifetime and execution-grant lifetime may differ; both must be checked.
- If policy changes while a transaction is pending, explicit rules must state whether to continue under the old version or force re-evaluation. Do not silently mix conditions from two versions.
- Grants backed by single-use codes must be consumed via mechanisms ensuring two concurrent requests cannot both succeed.

At final commit, the server must re-check current state and grant validity while recording grant consumption consistently with credential updates. Do not validate a code once at the start of the flow and let all later steps run freely.

## 10. Recovering with Weaker Evidence: Limits and Rebuilding Trust

Users can genuinely lose all strong methods. Policy cannot solve this by demanding they use the lost method. However, dropping all conditions creates a takeover vector.

One design approach distinguishes outcomes:

1. **Insufficient evidence:** no credential changes permitted yet; may supplement evidence or escalate.
2. **Permitted to continue a scoped transaction:** execute only the approved step, no full session granted.
3. **Recovered within approved scope:** complete change, handle lost methods, and apply corresponding session policy.

Additional controls may include notifications to pre-existing channels, waiting periods, independent review, and restrictions on consecutive changes. Selection must fit account value, takeover detection capability, and usability needs.

These controls do not generate ownership evidence on their own. Waiting out a timer does not prove the requester is the account owner. Lack of objection to a notification also does not prove legitimacy, as a locked-out owner may no longer receive notifications.

### A New Authenticator Does Not Resolve the Validity of the Prior Decision

An adversary mistakenly accepted via a weak path can register a passkey that works entirely per protocol. Subsequent authentications with that passkey may be technically valid, yet the original authorization decision remains wrong.

Therefore, creating a new authenticator must not erase provenance of the recovery path used or clear active restrictions. The system should store enrollment provenance and recovery state needed to enforce policy.

The purpose of re-establishing strong methods is protecting future access after the recovery decision has met its conditions. It cannot substitute for missing evidence in that decision itself.

## 11. Session Control as the Continuation of Trust Decisions

An approved transaction should not automatically become a full-privilege login session. Authority to change a credential and authority to use the entire account are related yet distinct decisions.

For instance, a password reset link may allow only setting a new password. The user must still satisfy applicable login requirements to access the account.

Post-change, policy must define:

- Which sessions or refresh tokens must be revoked due to the incident or change type.
- Which authenticators or backup codes must be invalidated because they were lost, exposed, or used.
- Which contact channels require verification before use in future recoveries.
- When a new session is issued and what privileges it carries.
- Which notifications and audit records must be generated.

If an adversary still holds a session authorized to edit recovery details, changing the password alone may not remove that access path. Conversely, do not assume every incident requires invalidating all safe methods; remediation scope must be driven by policy and incident context.

When device compromise is suspected, generating a new secret directly on that device may keep leaking secrets. A recovery path should permit using a different environment per policy and not treat a new device solely as grounds to automatically reject the legitimate owner.

## 12. Practical Scenario

Linh uses a password, TOTP on a phone, and a passkey on a separate security key. Linh reports losing the phone, still holds the security key, and is accessing from a new computer.

With only a simple scoring table, the system might treat the new computer as high risk and force Linh to receive SMS on the lost phone. That choice fails to reflect available evidence.

Under an action-based policy:

1. Linh selects the request to replace TOTP due to device loss.
2. The server re-verifies using the passkey already bound to the account, per protocol and path requirements.
3. The system evaluates context, credential state, and transaction scope; the new computer is contextual data to assess, not an automatic invalidation of valid evidence.
4. The transaction permits only replacing the lost TOTP and handles related sessions per policy.
5. If Linh also wants to change the recovery email, that is a separate action requiring separate evaluation.

Now change the assumption: Linh lost the security key too, has no backup codes, and reports the email might be compromised. Receiving a code via that very email does not solve the problem. The system must transition to another defined path, or keep the request in an insufficient-basis state if no suitable path exists.

The decision point is **which evidence remains trustworthy for which action**, not how many screens Linh clicked through.

## 13. Common Design Flaws

| Flaw | How Strength Ordering Breaks | Remediation Direction |
| --- | --- | --- |
| Every method creates the same full session | Limited-assurance evidence receives the same rights as stronger paths | Grant privileges by action and approved recovery path |
| Summing contextual signals to skip mandatory evidence | Easily spoofed or co-dependent data replaces a core condition | Keep mandatory requirements separate from supplemental risk scoring |
| Receiving code at new email and using it to allow changing email | Requester chooses where evidence is delivered | Rely on pre-change anchors or other permitted verification paths |
| Counting TOTP and backup codes as independent in all cases | Both may reside in the same compromised vault | Assess dependency relationships and compromise context |
| Allowing support to bypass requirements for urgent cases | Manual path becomes the easiest bypass | Define permissions, exception conditions, approvals, and auditing |
| Enrolling new passkey immediately clears all restrictions | New authenticator may be issued to a wrongly verified requester | Retain provenance and active recovery conditions |
| Checking once upfront and skipping checks at commit | Grants can expire, be revoked, or be used concurrently | Re-check and consume grants consistently with the change |
| Applying one policy to both regular users and admins | Consequences of mis-granting differ vastly | Define requirements by account class and privilege scope |

Rate limiting and anti-abuse mechanisms must also protect paths susceptible to repeated guessing. However, rate limiting does not make weak evidence strong: it reduces guessing and harassment, not proving who the requester is.

## 14. Self-Check Questions

### Question 1: Is a single-use OTP always stronger than a password?

No general conclusion can be drawn. An OTP may reduce reuse of an old code, yet it can still be phished or used first by an adversary. Evaluate where the code is received, verification conditions, and which actions the code authorizes.

### Question 2: If both a backup code and email are valid, can they be counted as two independent pieces of evidence?

Only when the threat model and available information support that assumption. If backup codes sit inside the compromised email, technical validity of both does not create two independent layers of defense.

### Question 3: Once a user enrolls a new passkey after recovery, can the initial recovery be considered strong enough?

No. The new passkey protects certain future authentications according to protocol properties. It does not prove the earlier decision to admit the registrant was correct.

### Question 4: Should a fallback path be deleted entirely because it is weaker than the primary path?

Assess both takeover risk and legitimate lockout risk. A fallback path can be provided with suitable evidence, privilege scope, and handling workflows. A weaker path should not automatically carry the same privileges as a strong path merely because both are labeled “recovery.”

## 15. What Must Be Explicitly Specified in a Policy

A factor strength ordering policy is readable and enforceable when it answers:

- Which action is being protected and what is the impact if mis-authorized?
- Which account types and loss scenarios does this path support?
- Which evidence is accepted, when was it linked, and how long is it valid?
- Which pieces of evidence can fail together or lose trustworthiness in the given incident?
- Which conditions are mandatory, and which only support risk evaluation?
- If strong evidence is absent, is the request held, escalated for review, or granted a narrow privilege?
- For which action can one verification be used and how is it consumed?
- Post-recovery, how are credentials, sessions, and remaining restrictions handled?
- Based on which policy version and evidence can the server and support staff explain the decision?

Strength ordering is valuable when it yields concrete decisions: which evidence to accept, which exact privileges to grant, and which controls to retain for residual risk. A secure recovery policy must protect the entire journey back into an account, not only the login screen.