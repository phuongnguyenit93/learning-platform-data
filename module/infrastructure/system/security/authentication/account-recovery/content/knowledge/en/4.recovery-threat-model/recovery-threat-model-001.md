# Stolen credential attacker: An attacker with stolen credentials

In the **Recovery Threat Model** chapter, an adversary that must be explicitly modeled is the **stolen credential attacker**: an attacker who already possesses a valid credential or access artifact belonging to the victim, yet does not necessarily control the entire account.

This adversary differs from someone merely guessing passwords. They may present a correct password, use a real recovery code, or hold an active session. If the recovery flow treats any valid piece of evidence as sufficient to replace every login method, the attacker can leverage the partial access they have obtained to establish persistent control.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this lesson focuses on that risk when a user loses a password, MFA, passkey, or authentication device. The objective is to accurately identify the adversary's capabilities, the boundaries that need protection, and the controls suited to each compromised artifact.

After this lesson, you will be able to:

- Describe an attacker according to the exact type of credential or access artifact they hold.
- Explain why knowing a password does not by itself suffice to replace MFA or recovery channels.
- Identify how a recovery flow can be exploited to turn temporary access into persistent control.
- Design constraints for tokens, sessions, and credential replacement operations.
- State the residual risks when backup evidence itself or multiple verification channels have been compromised.

## 1. Defining the threat actor by specific capabilities

In the authentication context, a **credential** is information or a structure used to prove access rights under a given mechanism. Familiar examples are a password and information associated with an authenticator. In recovery analysis, recovery codes, recovery tokens, and session artifacts must also be considered because they can grant authority to the party holding them.

One should not collapse everything into the conclusion "the attacker has a credential, therefore they have full control." You must state precisely what they hold, where it can be used, and what they still lack.

| What the attacker has | Capabilities they may have | What must not be assumed |
|---|---|---|
| Plaintext account password | Pass the password check if the password has not been changed | Bypassed MFA, controls the email, or possesses a recovery code |
| Leaked password hash | May attempt offline password recovery via guessing depending on protection | The hash can always be used directly at normal login endpoints |
| Unused recovery code | Can perform operations designated by policy for that code | Has administrative privileges or recovery rights on other accounts |
| Password reset token | Can change the password within the token's scope if still valid | Has permission to disable MFA or add a passkey |
| Session cookie or bearer token | Can exercise the permissions the session or token actually carries | Knows the password, has the authenticator, or is allowed to modify all security settings |
| Control of the recovery mailbox | Can receive instructions, codes, and notifications sent to that mailbox | Controls an independent factor outside the mailbox |
| Device containing a passkey | May have an opportunity to use the passkey depending on lock state and protection mechanisms | Simply holding the device guarantees use of the private key |
| Ability to use the private key of a valid passkey | Can satisfy authentications where that authenticator is accepted | Automatically has permission to bypass all business checks or additional requirements |

Session tokens and API keys may belong to access mechanisms distinct from the user's login credentials. Regardless of naming differences, the threat model must still account for them if they can call security APIs or create new access paths.

A credential's public identifier or the public key stored on the server is not equivalent to possessing the private key. Likewise, knowing the victim's email address does not mean controlling their mailbox.

## 2. Baseline model: Has password, does not have MFA

For consistent analysis, start by choosing a bounded model:

```text
Target account:
  Has a password and MFA enrolled.
  Has a dedicated recovery channel and fallback policy.

Attacker has:
  Victim's email or username.
  Current password in usable form.
  Ability to call public endpoints and initiate a recovery request.

Attacker does not yet have:
  An accepted MFA authenticator.
  A valid recovery code.
  Control over the recovery channel.
  A session that has completed all login requirements.
  Access to the database or server secret keys.

Attacker's goals:
  Replace or disable MFA in order to log in.
  Enroll a credential under their own control.
  Change the recovery channel to maintain control.
```

This is an assumption for one branch of analysis, not a description of every incident. When a stolen session or compromised mailbox is also involved, the model must be expanded instead of continuing to apply conclusions from the password-only compromise case.

### Assets to protect

Business data is not the only asset. In a recovery flow, critical assets include:

- Authority to decide which authenticators are accepted by the account.
- Channels that will receive future recovery authority.
- Recovery codes and tokens capable of changing login methods.
- Sessions, refresh tokens, API keys, and device trust markers.
- Access capability of the legitimate account owner.
- Integrity of evidence, approval decisions, and audit records.

An attacker who cannot yet read data can still cause harm by locking the account owner out of access or changing the recovery channel to prepare for subsequent takeover.

## 3. Why is the recovery flow attractive to someone who already knows the password?

MFA may be blocking normal login. Someone who knows the password will look for an operation with lower requirements that still allows removing that very MFA layer.

A common risk chain takes the form:

```text
Has correct password
  -> Issued a login context that has not completed MFA
  -> Recovery endpoint mistakes that context as sufficiently trusted
  -> Allows replacing MFA or adding a credential
  -> Logs in using a factor controlled by the attacker
```

The failure point is the transition from **having verified one factor** to **being allowed to modify the account's authentication paths** without sufficient evidence as required by policy.

### Re-asking for the already-compromised password does not create independent evidence

Suppose the flow to disable MFA asks the user to re-enter their password. A re-entry step can be useful in certain contexts, such as restricting actions from an unattended session. However, in a model where the attacker already has the password, that step does not stop the adversary.

A "reauthentication" operation must be evaluated by the factor actually used to reauthenticate. One cannot judge solely by the name of the step or the fact that it occurred recently.

### Losing a factor must not automatically become permission to skip the factor

The claim "I lost my phone" describes a request, not proof of identity. If a password and a lost-phone claim are all it takes to remove MFA, MFA no longer stops an attacker who knows the password in that scenario.

The system needs a viable recovery path for legitimate users, but that path must require backup evidence or an appropriate verification process. Lack of evidence cannot be solved by treating an urgent claim as substitute proof.

## 4. Attack goals to place side by side

An attacker may seek several different outcomes. Checking only for successful login misses the remaining goals.

```mermaid
flowchart TD
    A[Already holds credential or access artifact] --> B[Bypass missing authentication factor]
    A --> C[Establish long-term access path]
    A --> D[Prevent account owner from regaining control]
    A --> E[Read data or perform actions permitted by session]
    B --> B1[Abuse recovery to replace MFA]
    C --> C1[Add passkey or factor held by adversary]
    C --> C2[Change recovery channel or create access key]
    D --> D1[Revoke account owner's factors]
    D --> D2[Abuse locks and recovery requests]
```

These branches are goals that may be independent or combined, not an assertion that every branch is feasible. For each branch, preconditions and preventive control points must be identified.

### Temporary access versus long-term control

A stolen session may expire. If that session is allowed to add a new passkey, the attacker can create a login path that persists after the old session has been revoked.

Similarly, changing the password may not end the incident if the adversary has added an authenticator, changed the recovery email, or created an API key. Remediation must review all access mechanisms that could have been created during the compromise window.

This is why credential and recovery channel management operations must be treated as sensitive actions, even when they do not directly transfer funds or export data.

## 5. Design flaws that create a path around MFA

### Accepting an incomplete login session as a full session

A system may create a temporary context after password verification to continue MFA. That context must be distinguished from a normal active session.

The following check is insufficient if `current_context` can be a context that has not completed MFA:

```text
if current_context has subject_id:
    allow_replace_mfa()
```

The existence of `subject_id` only tells the system which account is being processed. It does not by itself indicate which requirements have been met or which operations are permitted.

### Allowing channel change first and using the new channel to self-verify

A flawed flow allows someone who knows the password to enter a new email, receive a code at that new email, and then treat that code as sufficient to replace MFA. The attacker has chosen their own evidence channel.

Verifying control over a new email may be necessary when changing email, but it only proves the actor controls the new address. It does not prove they have authority to replace the old channel or recover the target account.

### Allowing recovery code download using only the compromised password

If a screen prior to completing MFA allows viewing or generating a set of recovery codes capable of replacing MFA, the system has handed over the exact evidence the adversary lacked.

Plaintext backup secrets should not be re-displayed through a context weaker than the protection requirement of the operation. Generating a replacement set of codes must also be controlled as a security change, with the old set handled according to policy.

### Using a valid token for the wrong purpose

A password reset token might be accepted by an MFA replacement endpoint because they share a generic "validate token" function. A token valid in signature or lookup value is not necessarily valid for the current operation.

Tokens must be bound to the account, tenant if applicable, purpose, usage site, expiration, and usage state. The client must not be able to alter `subject_id`, `operation`, or permission type via submitted data.

### Issuing a full session after a narrow recovery step

After setting a new password, the system automatically returns an MFA-completed session without a corresponding verification step. In that case, the password reset path inadvertently becomes an MFA bypass.

If only the password was changed and MFA remains active, the subsequent login path must enforce MFA according to policy. If a recovery flow is designed to issue a different session, the session's trust level and restrictions must be explicitly decided.

## 6. Designing recovery decisions by evidence and operation

A sound policy starts with the question: **What is the party holding this evidence allowed to change, and under which compromise model?**

For example, under a password-only compromise model:

| Request | What a correct password can support | What still needs a separate decision |
|---|---|---|
| Continue MFA-protected login | Completes the password step | Accepted MFA factor or recovery path |
| Reset password via backup channel | Adds context if policy uses it | Evidence authorizing reset and scope of authority |
| Replace lost MFA | Insufficient to exclude someone who already knows the password | Backup evidence or appropriate approval process |
| Enroll a replacement passkey | Does not by itself prove authority to add login methods | Authority to enroll for the target account and context |
| Change recovery email | Does not prove control over the old channel | Channel change policy and new channel verification |

No single type of backup evidence is always sufficient for every account type. One must evaluate the impact of false acceptance, remaining factors, and independence between them. An administrative account may require different conditions than a low-impact personal account.

### Separating verification outcomes from granted authority

The server should explicitly record:

```text
Verified:
  Which evidence type, at what time, under which policy.

Permitted:
  Which operation, on which account and tenant, within which case.

Constraints:
  Expiration, usage count, revocation conditions, and session restrictions.

Unproven:
  Which factors or permissions remain unsatisfied.
```

A single `verified = true` flag is usually insufficient to capture this information.

Conceptual pseudocode for an MFA replacement decision:

```text
authorize_mfa_replacement(case, evidence_summary, account):
    require case.operation == "mfa.replace"
    require case.subject_id == account.id
    require case.tenant_id == account.tenant_id
    require case is active and not expired
    require account state permits this recovery operation
    require evidence_summary was validated by trusted server logic
    require evidence_summary is bound to this case and purpose
    require current_security_context_matches(case, account)

    decision = recovery_policy.evaluate(
        operation = "mfa.replace",
        account_context = account,
        evidence = evidence_summary
    )

    if decision does not satisfy required conditions:
        return ADDITIONAL_EVIDENCE_OR_DENIAL

    return NARROW_ONE_TIME_RECOVERY_GRANT
```

`evidence_summary` is not a self-asserted list submitted by the client. It must reflect checks that actually took place on the server. Nor may the policy accept a standalone password for MFA replacement under the model being examined.

Issuing a grant is not yet the factor replacement step. At application time, the system must still re-verify the grant, expiration, security state, and consume the grant atomically alongside the corresponding change.

## 7. Controls across each stage of the recovery flow

| Stage | Risk from stolen credentials | Required controls |
|---|---|---|
| Initiation | Using victim info to enumerate accounts or cause spam | Enumeration-resistant responses, rate limiting, and no automatic account lockout from unverified requests |
| Evidence selection | Reusing the compromised factor to bypass remaining protections | Per-operation policy; never count the same secret twice as two independent pieces of evidence |
| Challenge issuance | Sending codes to a channel just chosen by the adversary | Use accepted channels and govern channel changes through a separate process |
| Evidence verification | Guessing codes, mixing cases, or replay | Attempt limits, context checks, expiration, and usage state enforcement |
| Grant issuance | Turning a narrow verification result into full authority | Grant bound to account, tenant, purpose, and explicit limits |
| Applying changes | Concurrent requests consuming the same token or altering out-of-scope attributes | Transactions or conditional updates, server-side payload and permission checks |
| Post-recovery | Leaving adversary sessions or added credentials intact | Appropriately scoped revocation, review of access methods inventory, and security notifications |

### Protecting tokens and recovery codes

Tokens must be generated from a cryptographic random source with adequate entropy, expiration, and usage limits. Storing token hashes reduces the impact of certain storage leaks; it does not protect tokens captured from browsers, emails, or logs.

Recovery codes are also valuable secrets. Short codes require additional controls suited to a smaller guessing space. Never write tokens, codes, or passwords into logs, telemetry, or support records.

For email links, consider leakage via referrers, third-party resources, and link scanners. A `GET` request that opens a page should not directly disable MFA or change credentials. State-changing actions must be appropriately protected; if cookie-based, CSRF must be addressed.

### Manual support is also inside the security boundary

An attacker who knows the password can use it to make their story sound more credible to support staff. Staff should not treat reciting a password, knowing a date of birth, or recounting public history as sufficient to bypass the process.

Evidence collection authority, approval authority, and change application authority must be clearly defined. High-impact operations may require independent approval and audit. Support processes should not ask users to hand over plaintext recovery codes to staff.

## 8. How does a stolen session change the model?

If the adversary holds a full session, they may not need to go through login or recovery to read data already permitted by that session. In that case, raising requirements only on the login screen is insufficient.

Operations such as replacing MFA, adding a passkey, changing the recovery channel, or creating access keys must check authentication level, recency, and dedicated policy. If reauthentication requires only a password that the adversary also holds, its preventive effect is limited.

### Changing the password does not automatically revoke every session

A server-side session can be revoked via state checked on access. With self-contained access tokens, changing a password or incrementing a version in the database has no immediate effect if resource services only check signature and expiration.

The threat model must state clearly:

- Which components check session state or version.
- Where refresh tokens are revoked.
- How long old access tokens can remain valid under the actual architecture.
- Whether API keys or non-session credentials fall within remediation scope.
- How errors or delays in propagating revocation events are handled.

If the system cannot yet guarantee immediate invalidation everywhere, it should not indicate to the user that all adversary access has stopped instantaneously.

### Credentials enrolled by the adversary must be handled separately

Revoking old sessions does not automatically remove a new passkey the adversary added. Changing the password also does not automatically revoke password-independent API keys.

After an incident, sensitive changes during the compromise window must be identified, policy applied to suspicious mechanisms, and the account owner given a proper verification and recovery path. The account owner should not be forced to rely on a new channel potentially set by the adversary.

## 9. Practical scenario: Correct password but insufficient authority to replace MFA

Linh has a store administrator account protected by a password and an authenticator app. The password was leaked via an external source. The attacker knows Linh's username and password, but does not have Linh's phone, recovery codes, or email access.

### Flawed design

| Step | System behavior | Why it is dangerous |
|---|---|---|
| Password check | Creates context with `userId` while awaiting MFA | This context does not satisfy full login requirements |
| Selects "Lost phone" | Only asks to re-enter the password | Reuses the exact secret that was already compromised |
| Chooses new MFA | Allows immediate device enrollment | Attacker replaces the very protection blocking them |
| Completion | Creates admin session and removes old MFA | Adversary gains persistent login path; owner may be locked out |

The risk is not about elevating from a regular user role to an admin role. The attacker obtains Linh's existing administrative role through a verification path that fails to meet the stated security requirements.

### Boundary-preserving design

1. The post-password context may only continue MFA or permitted recovery steps; it cannot call general security management APIs.
2. A lost-phone claim opens an `mfa.replace` case; it does not auto-approve MFA replacement.
3. Policy requires accepted backup evidence, which may include a remaining authenticator, a recovery code, or a support process appropriate for an admin account.
4. If the adversary knows only the password, the case fails to meet MFA replacement conditions. The system does not send recovery authority to a new email they enter.
5. When Linh performs legitimate recovery, the issued grant covers only the needed operation, is time-bounded, and is single-use.
6. After applying changes, the system handles sessions, old factors, suspicious changes, and notifications per policy.

If no sufficiently strong evidence remains, the workflow must route to a pre-designed support path or withhold changes. Having a harder path for total factor loss is something to prepare for in advance, not a reason to lower requirements as soon as an urgent claim arrives.

## 10. Detection and response when credential compromise is suspected

Observable signals may include:

- Correct password followed by repeated MFA failures, then opening an MFA replacement request.
- Repeated code resends or invalid evidence submissions within the same case.
- Enrolling a new credential and immediately changing the recovery channel or creating access keys.
- Security changes from an unusual context compared to the active session.
- Multiple accounts exhibiting the same request pattern from related sources.

These signals do not by themselves prove an attack. A user who genuinely lost their phone may also switch devices and networks, and someone traveling may log in from a new location. Signals must be combined with evidence to choose an appropriate response, avoiding treating a single attribute like an unfamiliar IP as conclusive proof.

### Audit data needed to support decisions

Record the case, verified evidence types, approved operation, outcome, and relevant security state without storing secrets. Data must suffice to answer who or which context requested the change, what evidence the server accepted, and which changes were actually applied.

Security notifications should go to appropriate pre-established channels, not solely to the newly changed channel. However, if the old channel was compromised, notifications there have limited effectiveness. Sending notifications is a detection measure; it does not replace verification and does not prove the account owner read them.

### Do not let responses become a disruption tool

Anyone can initiate certain unverified requests. If every request permanently locks the account or revokes all sessions, an adversary can launch availability attacks without needing any credentials.

Distinguish between rate-limiting abusive sources, closing a case, and suspending an account. Stronger actions require appropriate justification while preserving a resolution path for legitimate users.

## 11. Residual risks that must be stated explicitly

### Backup evidence itself may have been stolen

A valid recovery code is proof of possessing a backup secret, not a guarantee that the person entering it is the real-world account owner. If policy accepts that code for an operation, an adversary who obtains it can meet the same condition.

Single-use codes and continuation grant expirations reduce replay risk; they do not stop a thief from using the code before the account owner does. Where codes are issued, stored, and used must be protected, with additional conditions considered for high-impact accounts.

### Multiple channels may be compromised together

The service password, mailbox, and recovery codes may all reside on the same device. Two steps across two screens are not necessarily two independent pieces of evidence.

If an adversary controls every piece of evidence the policy relies on, the system may be unable to distinguish them from the account owner using those pieces alone. In such cases, alternative backup mechanisms, incident response procedures, and detection capabilities are needed rather than claiming that adding another confirmation screen is enough.

### Waiting periods and known devices do not by themselves prove identity

A waiting period can slow takeover and create detection opportunities. A known device can serve as a supporting signal. Neither replaces missing evidence, especially when that device or session has also been stolen.

### Secure recovery still requires practical usability

A policy that only accepts the lost authenticator leaves legitimate users with no way back. Backup authenticators, recovery codes, notifications, and support workflows must be prepared before an incident, with evidence commensurate to the risk.

The goal is a usable recovery path with clearly defined protections, not reducing every case to a weak channel or denying everyone who loses a device.

## 12. Threat model review questions

1. Does the adversary hold a plaintext password, hash, token, session, or the ability to use an authenticator?
2. What is definitely not controlled by the adversary under the model being examined?
3. Which APIs can a session that has not completed MFA call?
4. Does the MFA replacement operation merely re-ask for the already-compromised password?
5. Can the adversary choose a new code delivery channel and self-verify authority to replace the old channel?
6. Can backup evidence be viewed or generated from a weaker context?
7. Are tokens and grants strictly bound to the account, tenant, purpose, expiration, and usage count?
8. Can two concurrent requests produce two grants from a single piece of evidence?
9. After changing the password, which sessions, passkeys, and API keys remain usable?
10. If the mailbox or device is also compromised, which conclusions of the baseline model no longer hold?

### Applied exercise

**Scenario:** A service requires a password and MFA at login. However, the "no longer have phone" endpoint allows anyone who knows the password to enter a new email, receive a code there, and enroll a replacement passkey. Afterwards, the system revokes the old MFA and issues a full session.

**Suggested analysis:**

- A password-only attacker model is already sufficient to exploit this design flaw.
- The new email is a channel chosen by the requester, not independent evidence of authority to recover the target account.
- Enrolling a passkey turned a compromised password into a persistent access path.
- Revoking the old MFA can simultaneously deprive the account owner of the factor they control.
- A full session was issued from a verification sequence that fails to meet the protection goal of MFA.

**Remediation direction:** Separate verification of the new email from authority to change channels and replace authenticators. Recovery authority must rely on policy-accepted evidence for the target account, be bounded, and be applied atomically. The resulting session must accurately reflect satisfied conditions; old and new access mechanisms must be handled under incident policy.

## 13. Key takeaways

A stolen credential attacker is an adversary who already holds part of the valid evidence. Recovery design must explicitly state **what that part permits and what still remains to be proven**, rather than inferring full authority from a single successful check.

When a password is compromised, re-asking for the password does not protect the MFA replacement step against that same adversary. When a session is stolen, changing the password does not automatically eliminate all access paths. When backup evidence is compromised, single-use enforcement does not prove the code user is the account owner. These boundaries form the basis for choosing appropriate recovery, revocation, and detection policies.
