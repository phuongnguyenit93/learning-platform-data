# Phishing resistant factors

## 1. Why must account recovery care about phishing-resistant factors?

A system can require passkey sign-in and still be taken over through the "I lost my device" feature. If that feature only asks for an email code and then lets anyone replace all authentication methods, attackers will choose the recovery path rather than confronting passkeys.

In this lesson, a **phishing-resistant factor** is an authenticator used over a protocol that enables the verifier to distinguish the genuine service, rather than expecting the user to always spot fake pages. One must evaluate the authenticator, the protocol used, and how the server verifies it.

This lesson focuses on three decisions in account recovery:

- When the user still has a valid authenticator, how should it be used to authorize replacing a device?
- When they lose all authenticators, which actions does recovery evidence permit?
- After enrolling a new passkey, when can full access be restored?

The running example is an account management service with the valid domain `https://accounts.example.com`. The illustrative states and policies below are a proposed design for this service, not mandatory state names from a standard.

## 2. Phishing resistance differs from adding another verification step

### 2.1. One-time codes can still be relayed

Suppose a user enters their password and TOTP into a fake site. The attacker can relay them immediately to the real service before the code expires. The code being single-use does not prevent the attacker's first use.

NIST distinguishes replay resistance from phishing resistance: manually entered OTP outputs are not bound to the right authentication session and therefore are not considered phishing-resistant. A mechanism can be replay-resistant yet still directly relayable. [NIST SP 800-63B-4, Phishing Resistance and Replay Resistance](https://pages.nist.gov/800-63-4/sp800-63b.html#phishing-resistance)

### 2.2. Comparison by role in recovery

| Method | Key point to understand | Potential role during recovery |
| --- | --- | --- |
| Password | Secret a user can type into a fake site | Partial evidence per policy; does not prove phishing resistance |
| SMS OTP or TOTP | Unexpired code can be relayed | Backup channel requiring dedicated risk controls |
| Manually entered recovery code | Secret that can be stolen or phished | Recovery evidence with specific usage scope |
| Push requiring only tap-to-approve | User can approve an attacker-created request | Do not infer phishing resistance from tapping alone |
| Passkey or security key using WebAuthn properly | Cryptographic proof bound to the verifier | Option to re-authenticate using an enrolled credential |
| Client certificate in an appropriate protocol | Must examine key proof and channel binding | Suitable for certain managed environments |

This table classifies intended use rather than placing every implementation of the same product category at a fixed assurance level. For example, a hardware token displaying an OTP and a FIDO2 hardware security key are two different mechanisms.

Similarly, "passwordless" only describes an experience without typing a password. An email magic link can also be passwordless without possessing WebAuthn's phishing-resistant properties.

## 3. Where do passkeys and WebAuthn make the difference?

Passkeys use key pairs: the service holds the public key, while the authenticator operates with the private key. Users can unlock locally via PIN or biometrics; biometric data is not sent to the service in place of a signature. [FIDO Alliance, Passkeys](https://fidoalliance.org/passkeys/)

In WebAuthn, credentials are scoped to an RP ID. Verification data contains the challenge, origin, and authenticator data; the server must check the expected values along with the signature. User verification requirements must also be checked against the UV flag. These are parts of the verification procedure specified by W3C, not fields meant only for logging. [W3C WebAuthn Level 2, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-2/#sctn-verifying-assertion)

For this lesson's example:

```text
Origin accepted by the service:
    https://accounts.example.com

RP ID configured by the service:
    accounts.example.com

Fake site:
    https://accounts-example.net
```

In a WebAuthn-compliant browser and authenticator model, the fake site above cannot request using a credential belonging to RP ID `accounts.example.com` as if it were the real service. Copying the UI and obtaining an HTTPS certificate for the fake domain do not make the two domains the same RP.

### User presence and user verification

Two concepts must be distinguished:

- **User presence (UP):** user interaction occurred, such as touching a security key.
- **User verification (UV):** the authenticator performed user verification via its mechanism, such as PIN or biometrics.

A touch is not implicitly equivalent to PIN verification. For replacing authentication methods, the illustrative design requires UV and enforces that requirement on the server. A UI displaying "Verified" is not a substitute for protocol results.

WebAuthn verification should be delegated to a library or service implementing the full protocol. Policy snippets in this lesson do not replace verifying signatures, origins, challenges, or authenticator data.

## 4. Phishing resistance and recoverability are two different axes

### 4.1. Synced passkeys

A synced passkey can appear on other devices within a user-authorized ecosystem. Syncing helps reduce cases where all sign-in means are lost.

However, design must account for how the sync account and infrastructure are protected. NIST specifies dedicated requirements on protecting keys in a sync fabric and controlling access to it. Syncing also means keys can leave a device, differing from AAL3's non-exportable key requirement. [NIST SP 800-63B-4, Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/)

Therefore, do not infer:

```text
Phishing-resistant
    => key definitely exists on only one device
    => all provider recovery workflows are equivalent
```

In a consumer service, synced passkeys may be a practical choice. For privileged accounts, organizations may recommend device-bound authenticators and independent backup methods after reviewing assurance requirements and operational feasibility.

### 4.2. Backup keys or devices

For example, a user has:

- An everyday authenticator.
- A backup security key registered beforehand and stored elsewhere.

If the primary device is lost while the backup key still works, the service can authenticate the user using a credential already bound to the account before the incident. This differs from a completely unauthenticated person asking to attach a new key.

Two copies relying on the same sync account do not necessarily provide the same independence as two separately managed methods. When designing backups, consider shared failure causes rather than merely counting devices shown in the UI.

## 5. Branching based on usable authenticators

### 5.1. An enrolled authenticator remains

A user reports a lost phone but still has a backup key. Illustrative flow:

1. Create an authenticator replacement request on the official domain.
2. Require fresh authentication using the enrolled backup key.
3. Verify the evidence and bind the outcome to the specific replacement request.
4. Permit registering the new credential according to policy.
5. Test-authenticate with the new credential before finalizing the switch.
6. Revoke the lost credential if determined to no longer be safe.
7. Notify of the change and handle related sessions based on incident status.

NIST encourages having multiple authenticators to reduce the need for account recovery, while requiring controls when binding new authenticators. NIST also distinguishes changing factors while still able to authenticate with another authenticator from account recovery when necessary authentication capability is lost. [NIST SP 800-63B-4, Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/)

### 5.2. All authenticators are lost

If the user has no usable credentials left, prompting "please use your old passkey" solves nothing. The service needs a dedicated recovery policy suited to the account type and pre-established evidence.

For instance, the service may accept a recovery code to open a limited recovery case, then apply additional verification steps before permitting new authenticator enrollment. Accounts with severe takeover consequences may require a review process distinct from regular accounts.

The key point is accurately recording the evidence source. Presenting a valid recovery code does not turn into a phishing-resistant authentication event.

## 6. A new credential does not prove who requested recovery

Consider this scenario:

```text
Attacker compromises victim's mailbox
    -> opens recovery link
    -> registers a passkey on attacker's device
    -> authenticates successfully with the newly created passkey
```

The final signature can be completely valid. It proves control of the new key, but cannot answer whether that key was attached to the right account with the account owner's permission.

This is a critical design deduction from separating **credential authentication** from **credential enrollment authorization**. Merging the two steps lets a system turn a weak recovery session into strong access simply by letting whoever holds the session create a passkey.

An illustrative state model:

```mermaid
flowchart TD
    A[Recovery request] --> B{Enrolled authenticator remains?}
    B -->|Yes| C[Re-authenticate with old credential]
    C --> D[Authorize authenticator replacement]
    B -->|No| E[Verify recovery evidence]
    E --> F[Limited recovery session]
    F --> G[Apply re-grant policy]
    G --> D
    D --> H[Enroll new credential]
    H --> I[Authenticate with new credential]
    I --> J[Complete recovery and handle sessions]
```

If policy at step G is not satisfied, the service keeps the request in a limited state or routes to review. Success at step I must never be used to bypass an unmet condition at step G.

## 7. Application-layer policy example

The pseudocode below illustrates authorizing a specific operation. It consumes server-generated verification results and does not implement WebAuthn itself.

```text
authorizeAuthenticatorReplacement(requestId, authenticatedSession):
    request = recoveryRequests.load(requestId)
    require request.isActive()
    require request.accountId == authenticatedSession.accountId

    evidence = serverEvidence.findFor(request.id)
    require evidence.accountId == request.accountId
    require evidence.requestId == request.id
    require evidence.purpose == REPLACE_AUTHENTICATOR
    require evidence.isFreshByPolicy()
    require evidence.isUnused()

    if evidence.kind == EXISTING_WEBAUTHN_CREDENTIAL:
        credential = enrolledCredentials.load(evidence.credentialId)
        require credential.accountId == request.accountId
        require credential.isActive()
        require credential.enrolledBefore(request.startedAt)
        require evidence.signatureAndProtocolChecksPassed
        require evidence.userVerified

    else if evidence.kind == RECOVERY_DECISION:
        require evidence.recoveryPolicySatisfied
        require evidence.authorizedActions contains REPLACE_AUTHENTICATOR

    else:
        deny()

    transaction:
        require evidence.consumeOnceIfStillValid()
        return grants.create(
            accountId = request.accountId,
            requestId = request.id,
            action = REGISTER_REPLACEMENT_CREDENTIAL,
            expiresAt = policy.expiryForReplacementGrant()
        )
```

Names like `serverEvidence` and `recoveryPolicySatisfied` represent trusted backend-generated data. The client cannot send a `true` flag to self-certify that policy has been met.

The illustrative design uses three constraints:

1. **Right account and request:** evidence for account A cannot be used for a request on account B.
2. **Right purpose:** evidence for a sign-in operation does not implicitly grant permission to replace an authenticator.
3. **Right timing and usage count:** short-lived grants are consumed atomically, preventing two concurrent requests from reusing one piece of evidence.

The returned grant only permits registering a replacement credential. It is not yet a full login session and does not authorize changing recovery addresses, exporting data, or executing transactions.

After enrollment, the app must complete an authentication step using the new credential, record the recovery outcome, and determine session permissions per policy. This step is independent of the registration grant just issued.

## 8. Recovery tokens, recovery codes, and sessions must be controlled separately

### 8.1. Expiring tokens do not become phishing-resistant factors

For password resets, OWASP recommends cryptographically random tokens of sufficient length, stored securely, single-use, and expiring; alongside abuse controls and avoiding leaking account existence via responses. [OWASP, Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

These properties protect the token. They do not create cryptographic binding to the right verifier equivalent to WebAuthn. In the illustrative design, a recovery token only opens a defined scope of operations.

Example:

```text
RECOVERY_LIMITED:
    allowed to view recovery case progress for the account itself
    allowed to submit additional evidence through permitted flows
    not allowed to change recovery email
    not allowed to disable all MFA
    not allowed to access sensitive data
```

Specific permissions must be checked on the backend for every endpoint. Hiding buttons in the UI creates no permission boundary.

### 8.2. Existing sessions must also be considered

OWASP recommends re-authentication when changing MFA factors rather than relying solely on an active session, and considering risk controls alongside independent notifications. A stolen session cookie can let an attacker request replacing an authenticator. [OWASP, Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

Applied to this lesson's example:

- Require fresh evidence for sensitive credential-replacement actions.
- Bind the re-authentication timestamp and purpose to the request being processed.
- Upon completing recovery, rotate session identifiers and invalidate temporary recovery grants.
- If signs of compromise exist, revoke related sessions and refresh tokens per incident policy.
- Send notifications to established channels, avoiding notifying only via an address newly changed in the same request.

Phishing resistance at sign-in does not replace post-login session protection.

## 9. Three scenarios to apply

### Scenario A — Lost phone, backup key remains

An has a pre-registered backup key. An uses that key to re-authenticate on the official domain and then enrolls a new device.

**Design decision:** prioritize the still-usable credential. Do not force An through a weaker recovery channel just because she clicked "Lost phone." Still handle the lost device's credential and sessions according to actual risk level.

### Scenario B — Only recovery code remains

Binh has a recovery code but no remaining everyday authenticator.

**Design decision:** accept the code within the published recovery policy scope. Do not log this event as `phishing_resistant_authentication`. For Binh's privileged account, for instance, require additional review to complete before granting permission to attach a new key.

If the holder of the code is actually an attacker, their ability to create a passkey does not make the review requirement disappear.

### Scenario C — Support agent receives request to disable MFA

Someone provides accurate name, date of birth, and document photos via support, then asks the agent to disable MFA immediately.

**Design decision:** plausible-looking personal data does not create a phishing-resistant authenticator. The support agent must go through an authorized recovery workflow with clear evidence and operation scope; support privileges must not be used to carve out a control bypass.

Waiting periods or notifications can aid anomaly detection, but do not replace sufficient evidence to re-grant access.

## 10. Limits of phishing-resistant factors

Phishing resistance addresses a specific threat class. It does not automatically solve all of the following:

- Malware controlling a legitimate device or browser.
- Cookies stolen after a successful authentication.
- Application vulnerabilities on a trusted origin.
- Abused support or administrative privileges.
- Improperly authorized enrollment of a new credential.
- Users tricked into performing a genuine action on the genuine service.

Therefore, when designing account recovery, clearly state **which evidence was checked, which credential existed beforehand, which action was authorized, and which session was granted at the end**.

A design with passkeys at the front door that skips these questions can still enable account takeover via recovery.

## 11. Self-check questions

1. Why can a single-use TOTP still be phished in real time?
2. Is a USB token displaying OTP automatically equivalent to a FIDO2 security key?
3. How does UP differ from UV when a user replaces an authenticator?
4. Why does a valid signature from a newly created passkey not prove the account owner requested recovery?
5. If an enrolled backup key remains, how should the service branch a lost-phone request?
6. Which sensitive actions must be blocked in a limited recovery session?
7. When using synced passkeys, what additional dependencies must be examined in backup planning?

Takeaway to be able to explain after the lesson: phishing-resistant factors support authenticating with the right service; re-granting account control must rely on a separately authorized and controlled recovery process.
