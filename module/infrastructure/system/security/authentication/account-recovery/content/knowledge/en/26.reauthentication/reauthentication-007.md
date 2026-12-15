# Reauthentication evidence

## Objectives and scope

**Reauthentication evidence** is evidence verified by a service to conclude that the person making a request still controls an appropriate authentication method for the exact account. Evidence must answer: who was authenticated, by which method, when, in which context, and which actions that result suffices for.

In the **Reauthentication** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson focuses on evidence quality and usage when users lose a password, MFA, passkey, or authentication device. The goal is to link risk evaluation, single-use tokens, identity verification, abuse prevention, and session control to reduce account takeover risk.

After this lesson, learners should be able to:

- Distinguish client-sent data, verifier-checked results, and authority to execute an action.
- Evaluate provenance, freshness, assurance level, binding, and replay resistance of evidence.
- Normalize outcomes from passwords, OTPs, passkeys, or IdPs without losing each method's constraints.
- Prevent using a credential newly created during recovery to legitimize an ungrounded authorization decision.
- Persist enough evidence for enforcement and auditing without retaining authentication secrets.

The profiles, states, timestamps, and data structures in this lesson are illustrative designs of a hypothetical service. They are neither mandatory standard formats nor proof that a system fully meets an AAL level.

## 1. Evidence is not just any data that looks user-related

### 1.1. Separating five layers of data

| Layer | Example | Practical value |
| --- | --- | --- |
| Identity | Username, email, account ID | Points out which account to examine |
| Context signals | IP, User-Agent, device cookie, behavior history | Supports risk evaluation, with varying reliability |
| Authenticator output | Entered password, OTP, WebAuthn assertion | Data requiring verifier inspection |
| Verification result | Accepted credential, subject, timestamp, verified properties | Basis for creating an evidence record |
| Authorization decision | Allow action, require more evidence, recovery, or hold | Result of applying policy to evidence and current state |

A matching display name does not prove ownership. A familiar IP does not itself prove the user controls an authenticator. An assertion containing a `signature` field is not yet accepted evidence if the server has not fully verified it.

OWASP recommends requiring reauthentication for sensitive features to reduce the risk of session hijackers or temporary browser users altering account details. [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)

The goal is not collecting ever more personal data. The goal is verifying a proof reliably linked to the account and request under review.

### 1.2. Distinguishing authentication from human identity proofing

Authentication typically proves control of one or more authenticators bound to an account. Real-world identity verification is a separate problem, which may enter recovery workflows if the service has a suitable identity baseline.

Using a passkey does not tell the RP the legal name of the person holding the device. A newly submitted ID photo also does not by itself prove the sender owns an account never previously linked to that document.

Support staff confirming business need, managers approving exceptions, and verifiers checking authenticators are different activities. Never log all of them together as `MFA_VERIFIED`.

### 1.3. Authentication evidence is not action authority

A user may validly reauthenticate yet be barred from creating API keys, have an account under security hold, or hit a post-recovery restriction period on the action.

Therefore, an evidence record should not mean "permitted to do anything". It describes a verified event; policy decides whether that event satisfies the current action's conditions.

## 2. Properties that determine evidence quality

### 2.1. Do not substitute aggregate scores for mandatory conditions

A conceptual model:

~~~text
Evidence accepted for action =
    trusted verification source and outcome
  AND exact account/tenant
  AND exact ceremony and context
  AND sufficiently fresh, right event checkpoint
  AND satisfies required authentication attributes
  AND no replay or out-of-scope use
  AND associated credential/state still accepted
~~~

This is a conjunction of conditions. Many favorable signals cannot compensate for an assertion with the wrong challenge, a token with the wrong audience, or a credential belonging to another account.

### 2.2. Table of properties to maintain

| Property | Question to answer | Example error if omitted |
| --- | --- | --- |
| Provenance and integrity | Who verified it, based on which protocol and trust configuration? | Trusting client-sent JSON `verified=true` |
| Subject binding | Which account, tenant, and issuer does evidence belong to? | Using B's authentication to change A's MFA |
| Ceremony/context binding | Which request and client context does the response belong to? | Replaying an assertion from an old ceremony |
| Freshness | When did the authentication event actually occur? | Using token refresh time as MFA time |
| Assurance properties | Which factors and attack resistances were checked? | Treating every six-digit code as equivalent to a passkey |
| Anti-replay | How could output or issued authority be reused? | Two concurrent requests both accepting one OTP |
| Current status | Did credential, epoch, policy, or hold change? | Using evidence from before credential revocation |
| Credential issuance source | Through which workflow was the authenticator bound to the account? | Creating a new factor and using it to mask a flawed initial recovery |

Evidence can be strong on one property yet lack another. For example, a valid cryptographic signature is insufficient if the signer does not belong to the target account or context fails requirements.

### 2.3. Unknown is not true

If the IdP does not return a needed attribute, or the verifier cannot determine it, keep its state unknown. Do not fill in `phishingResistant=true` because a token contains the word `mfa`, and do not infer biometrics just because the UI shows a fingerprint icon.

For actions mandating that property, unknown facts can require alternative evidence or keep the action unexecuted. There is no need to lock every low-sensitivity feature just because one action lacks sufficient evidence.

## 3. What does each method type actually provide?

### 3.1. Re-checked password

A right password, verified by the current verifier for the exact account, proves the sender knew an accepted secret at that moment. It does not itself prove device control, a second factor, or phishing resistance.

If the password was just reset, retain information about the change event and related recovery context. Re-entering the new password does not automatically clear post-recovery restrictions.

The server must not store a copy of the password in the evidence record. What should be saved is the verification event, credential version, and accepted properties—not data usable to sign in on the user's behalf.

### 3.2. TOTP and other OTPs

A properly verified OTP proves the demonstration corresponding to the deployed method. For TOTP, the verifier must inspect credential, time window, and reuse prevention; a valid code does not prove it came from the original physical device.

NIST requires an OTP to be accepted only once within its validity period. Meanwhile, manually entered OTPs are not considered phishing-resistant because output does not automatically bind to the exact verifier session. [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/)

In applications, anti-replay must cover concurrent requests and multiple verifier nodes. Checking "code valid" and recording used state in separate operations can allow two requests through together.

Binding an OTP to a server-side recovery form aids coordination, yet does not turn TOTP into a relay-resistant protocol or a signature over action content.

### 3.3. Codes via SMS/email and push

A code sent to a channel and entered accurately proves access to that channel under the mechanism's assumptions. It does not prove real-world identity, control of an old device, or independence from other evidence.

Email used for recovery, address verification, and ordinary authentication should not be merged into one evidence type with identical assurance. Policy must define each mechanism's exact role, including limits of applicable standards.

For push, outcomes must bind to the specific authentication transaction and target account. A "tapped approve" notice lacking trustworthy context is not enough to unlock every action.

Never treat number matching, confirmation screens, or having two devices as guaranteed phishing resistance across all deployments. Evaluate the protocol and attributes actually verified by the verifier.

### 3.4. Passkey/WebAuthn assertion

WebAuthn provides assertions proving control of a credential key. The RP must verify via an appropriate library: account/credential, challenge, origin, RP ID, signature, and required flags. UP and UV have distinct meanings; user presence does not replace user verification. [W3C WebAuthn Level 3 — Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion)

When creating an evidence record, log verified attributes rather than "user scanned fingerprint". The RP usually does not know the exact local unlock gesture and never receives biometric templates.

A synced passkey does not prove a single physical device. Backup flags or device labels are not independent proof of identity or the platform account's recovery history.

A valid signature also does not itself prove the user read and approved specific business content. When action-level binding is needed, the application must manage context and payload properly.

### 3.5. Recovery codes or backup authenticators

A registered backup authenticator can satisfy normal reauthentication paths if it meets policy. Recovery codes may belong to a restoration workflow with separate criteria.

NIST distinguishes account recovery methods and requires recovery proportional to assurance level rather than treating every backup code as full login authority. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/)

Never automatically demote all backup mechanisms to "not MFA", nor automatically promote all recovery codes to "MFA sufficient for administration". You must know how codes were issued, how they are verified, whether they are single-use, what evidence they combine with, and which purpose they serve.

### 3.6. Sessions, cookies, and device proof

A valid session secret maintains a previously granted context. It is not itself a fresh authentication event with the original authenticator. A successfully used refresh token also does not itself generate fresh MFA evidence.

IP addresses, browser fingerprints, and "familiar device" cookies are context signals. Proving control of a device key via a suitable protocol can be stronger, yet still requires determining whom the key is bound to and which profile accepts it.

Never use control of a newly generated client key to conclude the user owns the account. Possessing a key and having that key bound to the right account are two separate conditions.
